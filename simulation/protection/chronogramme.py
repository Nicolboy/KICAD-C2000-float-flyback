"""Écrit chronogramme.html (page autonome) à partir de runs/*.raw ; lancer chaine.py avant."""
import json
from chaine import ICI
from chrono_donnees import donnees

f = lambda x, n=2: f"{x:.{n}f}".replace(".", ",")
D = donnees()
for d in D.values():
    z = d["L"].pop("z"); d["L"]["nf"] = [1 - z[0]] + z[1:]                 # la carte sort /FAULT (TP35)
    d.update(vth=.927, ymax=1.25, seg=[d["t"]], rampe=False)
e = lambda s, k, n: D[s]["L"][k][n]                                        # instant de la n-ième bascule de k
crete = lambda s, a, b: max(y for x, y in zip(*D[s]["A"]["i"]) if a <= x <= b)


def scen(s, nom, etapes, **k):
    # le curseur se pose 2 ns après la bascule, pour montrer l'état obtenu
    D[s].update(nom=nom, etapes=[dict(t=round(t + .002, 4), titre=a, texte=b) for t, a, b in etapes], **k)


s = "regulation"
scen(s, "Régulation normale", [
    (e(s, "gate", 1), "Le PWM monte, Q1 se ferme", "U1 commande la grille de Q1. Le courant monte dans le transformateur, et la rampe repart de 0."),
    (e(s, "lebl", 1), "Le masquage se termine", f"Pendant {f(e(s, 'lebl', 1))} µs, les comparateurs étaient ignorés, le temps de laisser passer le pic de commutation. À partir d'ici, ils sont écoutés."),
    (e(s, "reg", 1), "La consigne est atteinte", "SOMME_REG (courant + rampe) passe au-dessus de I_CONSIGNE. U2 met REG_TRIP à 1."),
    (e(s, "qt", 1), "L'ordre de coupure est mémorisé", f"L'ordre traverse U8 (/PRE_REG à 0), puis U26 (/PRE à 0), et U18 met Q_TRIP à 1. Tout cela prend {f((e(s, 'qt', 1) - e(s, 'reg', 1)) * 1e3, 0)} ns."),
    (e(s, "q1", 2), "Q1 s'ouvre", f"{f((e(s, 'q1', 2) - e(s, 'reg', 1)) * 1e3, 0)} ns après REG_TRIP. Le courant s'arrête à {f(crete(s, 0, 5), 1)} A."),
    (e(s, "pre", 2), "Le comparateur retombe, la mémoire reste", "Le shunt ne voit plus de courant, donc REG_TRIP revient à 0. Q_TRIP reste à 1. Sans cette mémoire, Q1 se refermerait aussitôt."),
    (e(s, "qt", 2), "Le PWM descend, la mémoire s'efface", "U18 remet Q_TRIP à 0. La carte est prête pour le cycle suivant."),
    (e(s, "gate", 3), "Le cycle recommence", "Toutes les 5 µs, la même séquence se répète.")], rampe=True)
s = "isole"
scen(s, "Un dépassement isolé", [
    (e(s, "gate", 1), "Le courant monte beaucoup trop vite", "Pour cet essai, le cœur est saturé pendant un seul cycle : le courant monte 15 fois plus vite que d'habitude."),
    (e(s, "reg", 1), "Trop de courant, mais encore masqué", "REG_TRIP est à 1, et pourtant rien ne coupe : le masquage n'est pas fini. C'est la limite de cette protection."),
    (e(s, "qt", 1), "Fin du masquage, coupure immédiate", f"À {f(e(s, 'lebl', 1))} µs, les comparateurs sont écoutés. La régulation réagit la première et Q_TRIP passe à 1."),
    (e(s, "q1", 2), "Q1 est ouvert, le dépassement est noté", f"Le comparateur de protection a vu lui aussi plus de 8,43 A. U21 le retient : OCP_CYCLE = 1. Le courant s'arrête à {f(crete(s, 0, 4), 1)} A."),
    (e(s, "y", 1), "Au cycle suivant, U23 prend le relais", "OCP_PREC = 1 veut dire « le cycle d'avant a dépassé ». OCP_CYCLE est remis à 0 pour surveiller le nouveau cycle."),
    (e(s, "qt", 3), "Ce cycle-là se passe bien", "La régulation coupe et COMP ne bouge pas. Pas de deuxième dépassement, donc pas de verrouillage."),
    (e(s, "y", 2), "Le dépassement est oublié", "OCP_PREC revient à 0. Le convertisseur a continué sans s'arrêter.")])
s = "defaut"
scen(s, "Deux de suite : défaut franc", [
    (e(s, "gate", 1), "La consigne est perdue", "Pour cet essai, I_CONSIGNE est bloquée à 2 V. La régulation ne coupera plus : il ne reste que la protection."),
    (e(s, "comp", 1), "Premier dépassement", "ISNS_AMP passe au-dessus de 0,927 V, soit 8,43 A. COMP passe à 1."),
    (e(s, "q1", 2), "Q1 est coupé pour ce cycle", f"L'ordre passe par U17, U13, U26 et U18. Le courant s'arrête à {f(crete(s, 0, 5))} A. OCP_CYCLE = 1 retient le dépassement."),
    (e(s, "y", 1), "Deuxième cycle : U23 se souvient", "OCP_PREC = 1. Q1 a une seconde chance : il se referme."),
    (e(s, "q1", 4), "Deuxième dépassement : verrouillage", "OCP_PREC et OCP_CYCLE sont à 1 ensemble. U24 met /FAULT à 0, la LED D6 s'allume et U19 prévient le C2000. Q1 est ouvert."),
    (e(s, "pwm", 5), "Le PWM remonte, Q1 reste ouvert", "/FAULT garde /PRE à 0, donc Q_TRIP reste à 1. Le PWM ne passe plus.")], ymax=2.25)
s = "rearme"; a, b = D[s]["t"]
scen(s, "Réarmement", [
    (e(s, "pwm", 1), "Le défaut est verrouillé", "Le PWM arrive encore, mais Q1 reste ouvert."),
    (e(s, "pwm", 2), "Le C2000 arrête le PWM", "ARM reste à 1 pour l'instant : C30 se vide lentement dans R38."),
    (e(s, "arm", 1), "ARM retombe", f"{f(e(s, 'arm', 1) - e(s, 'pwm', 2), 0)} µs après l'arrêt du PWM. ARM à 0 efface les trois bascules du défaut."),
    (e(s, "qt", 1), "La voie est libre", "/FAULT remonte, /PRE remonte, puis Q_TRIP s'efface."),
    (e(s, "gate", 1), "Le PWM revient, Q1 conduit", "La consigne est redevenue normale. La coupure à chaque cycle est active tout de suite."),
    (e(s, "arm", 2), "La surveillance du défaut reprend", f"C30 est rechargé en {f(e(s, 'arm', 2) - e(s, 'pwm', 3), 1)} µs. ARM = 1 : les bascules peuvent de nouveau compter les dépassements."),
    (e(s, "qt", 2), "La régulation a repris", "Q1 est coupé par la consigne, comme en marche normale.")],
     seg=[[a, 5.2], [119.6, 122.4], [303.8, b]], ymax=2.25)
s = "alterne"
scen(s, "Un cycle sur deux", [
    (e(s, "x", 1), "Un dépassement", "Pour cet essai, le cœur sature un cycle sur deux, avec les retards les plus longs des fiches. OCP_CYCLE = 1."),
    (e(s, "y", 1), "Cycle suivant : U23 se souvient", "OCP_PREC = 1. Un deuxième dépassement maintenant verrouillerait."),
    (e(s, "qt", 3), "Mais ce cycle est normal", "COMP ne bouge pas."),
    (e(s, "y", 2), "Le dépassement est oublié", "OCP_PREC revient à 0, juste avant le dépassement suivant."),
    (e(s, "x", 3), "Nouveau dépassement", "OCP_CYCLE = 1, mais OCP_PREC = 0 : les deux ne sont jamais à 1 ensemble."),
    (e(s, "y", 4), "Et ainsi de suite", "Q1 est coupé à chaque fois, mais le défaut ne se verrouille jamais. La LED reste éteinte et le C2000 n'est pas prévenu.")])
h = (ICI / "chronogramme.tpl.html").read_text(encoding="utf-8").replace("/*DONNEES*/", json.dumps(D, ensure_ascii=False, separators=(",", ":")))
(ICI / "chronogramme.html").write_text(h, encoding="utf-8"); print("chronogramme.html", len(h) // 1024, "ko")
for k, d in D.items(): print(k); [print("  ", x["t"], x["titre"], "|", x["texte"]) for x in d["etapes"]]


def image():
    """figures/chronogramme.png : la situation « défaut franc », sans les boutons (Edge sans fenêtre)."""
    import pathlib, subprocess, tempfile
    d = pathlib.Path(tempfile.mkdtemp()); i = h.rindex("</script>")
    js = """;document.head.insertAdjacentHTML('beforeend','<style>.rang,.sous,.note,#etape{display:none!important}h1{margin-bottom:12px}.grille{align-items:stretch}.droite{display:flex;align-items:center}.droite .bloc{border:0;background:none;width:100%}</style>');
document.querySelector('h1').textContent='Deux dépassements de suite : coupure à chaque cycle, puis défaut verrouillé (simulation)';choisit('defaut');etape(4);"""
    (d / "p.html").write_text(h[:i] + js + h[i:], encoding="utf-8")
    subprocess.run([r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={d / 'profil'}",
                    "--force-device-scale-factor=1.5", "--window-size=1400,848", "--virtual-time-budget=1500", f"--screenshot={ICI / 'figures/chronogramme.png'}", (d / "p.html").as_uri()], check=True, capture_output=True)


image()
