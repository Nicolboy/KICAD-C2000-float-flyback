"""Étape 4a : contrôles demandés par la revue, sur la boucle VMC en R1.

1. Stationnarité (sans simulation) : L sur chaque moitié de la fenêtre de
   mesure contre L sur toute la fenêtre, aux points 125 à 200 Hz.
2. Linéarité : amplitude d'injection ×0,5 et ×2 à 143 et 160 Hz (autour de
   fc). Attendu : L inchangé à ±0,5 dB et ±3° si le banc est linéaire.
3. Isolement de la cause : boucle VMC avec C_nœud + clamp seuls (k = 1, pas
   de fuite), à 143, 200, 500 et 2 000 Hz. Si le gain revient à celui de
   l'étape 3, la chute vient de la fuite ; sinon, de C_nœud.

Usage : python controle_etape4a.py [--mesure]
Sortie : etape4a_controles_resultats.json.
"""
import functools
import json
import math
import pathlib
import sys
import time
import tomllib

import numpy as np

import boucle_etape4a as b4

print = functools.partial(print, flush=True)
ICI = b4.ICI
g3 = b4.g3
NB = "vmc_R1_R1"
B = next(b for b in g3.ATT["boucles"] if f"{b['correcteur']}_{b['point']}" == NB)
LIN = [(n, k) for n in (1400, 1250) for k in (0.5, 2.0)]
CN = (1400, 1000, 400, 100)


def cas():
    fp = ICI / f"banc_boucle_{NB}.toml"
    l = []
    for n, k in LIN:
        d = ICI / "runs" / "controles" / f"lin_n{n}_x{k:g}"
        d.mkdir(parents=True, exist_ok=True)
        p = d / "c.cir"
        p.write_text(b4.ajoute(g3.netlist(B, dict(n=n, f=200e3 / n), b4.PAS, g3.AMPL_REL * k)), encoding="utf-8")
        l.append(dict(type="lin", n=n, k=k, cir=p, fiche=fp))
    fcn = ICI / f"banc_boucle_{NB}_cn_seul.toml"
    f = fp.read_text(encoding="utf-8")
    a = 'k = 0.9798, fuite 0,40 µH ; C_nœud 2 nF et clamp SMCJ43A entre SW_PRI et GND'
    assert a in f
    fcn.write_text(f.replace(a, "k = 1 (sans fuite) ; C_nœud 2 nF et clamp SMCJ43A entre SW_PRI et GND")
                   .replace('k_couplage  = "datasheet"       # 0,9798, fuite 0,40 µH typ. MSD1514 p.2',
                            'k_couplage  = "POSEE"           # 1 : contrôle sans fuite'), encoding="utf-8")
    for n in CN:
        d = ICI / "runs" / "controles" / f"cn_seul_n{n}"
        d.mkdir(parents=True, exist_ok=True)
        p = d / "c.cir"
        t = b4.ajoute(g3.netlist(B, dict(n=n, f=200e3 / n), b4.PAS))
        t = t.replace(f"K1   L1 L2 {b4.A4['K_FUITE']:.6f}\n", "K1   L1 L2 1\n")
        assert "K1   L1 L2 1\n" in t and "Cn   np 0" in t
        p.write_text(t, encoding="utf-8")
        l.append(dict(type="cn", n=n, cir=p, fiche=fcn))
    return l


def main():
    cirs = cas()
    if "--mesure" not in sys.argv:
        ko = sum(b4.gd.avant_vol(c["cir"].read_text(encoding="utf-8"),
                                 tomllib.loads(c["fiche"].read_text(encoding="utf-8"))).refuse for c in cirs)
        print(f"gendarme : {len(cirs)} netlists, {ko} refus")
        if ko:
            raise SystemExit("refusé")
        t0 = time.time()
        rs = b4.lance_parallele([{"netlist": c["cir"], "dossier": c["cir"].parent, "timeout": 3600} for c in cirs])
        print(f"lot : {len(cirs)} cas en {time.time() - t0:.0f} s, {sum(not r['ok'] for r in rs)} échecs")
    base = {}
    for n in set([n for n, _ in LIN] + list(CN) + [1600, 1400, 1250, 1000]):
        raw = ICI / "runs" / f"boucle_{NB}" / f"n{n}" / f"{NB}.raw"
        if raw.exists():
            base[n] = b4.phaseurs(raw)
    st = lambda z: dict(db=20 * math.log10(abs(z)), deg=math.degrees(np.angle(z)))   # noqa: E731
    out = dict(date=time.strftime("%Y-%m-%d"), stationnarite=[], linearite=[], cn_seul=[])
    for n in (1600, 1400, 1250, 1000):
        m = base[n]
        out["stationnarite"].append(dict(n=n, f=200e3 / n, moitie1=st(m["L1"] / m["L"]), moitie2=st(m["L2"] / m["L"])))
    for c in cirs:
        m = b4.phaseurs(c["cir"].with_suffix(".raw"))
        if c["type"] == "lin":
            out["linearite"].append(dict(n=c["n"], f=200e3 / c["n"], k=c["k"], **st(m["L"] / base[c["n"]]["L"])))
        else:
            r3 = next((p for p in b4.R3[NB]["points"] if p["n"] == c["n"]), None)
            e = dict(n=c["n"], f=200e3 / c["n"], L=b4.cpx(m["L"]),
                     L_4a=b4.cpx(base[c["n"]]["L"]) if c["n"] in base else None,
                     L_etape3=dict(mag_db=r3["mag_db"], phase_deg=r3["phase_deg"]) if r3 else None,
                     modele_etape0=dict(zip(("mag_db", "phase_deg"), b4.modele(NB, 200e3 / c["n"]))))
            out["cn_seul"].append(e)
    for s in out["stationnarite"]:
        print(f"stationnarité {s['f']:6.1f} Hz : moitié 1 {s['moitie1']['db']:+.2f} dB {s['moitie1']['deg']:+.1f}°, "
              f"moitié 2 {s['moitie2']['db']:+.2f} dB {s['moitie2']['deg']:+.1f}°")
    for s in out["linearite"]:
        print(f"linéarité {s['f']:6.1f} Hz ×{s['k']:g} : {s['db']:+.2f} dB {s['deg']:+.1f}°")
    for s in out["cn_seul"]:
        print(f"C_nœud + clamp seuls {s['f']:6.0f} Hz : {s['L']['mag_db']:+.2f} dB {s['L']['phase_deg']:.1f}°"
              + (f" | 4a {s['L_4a']['mag_db']:+.2f} dB {s['L_4a']['phase_deg']:.1f}°" if s["L_4a"] else "")
              + (f" | étape 3 {s['L_etape3']['mag_db']:+.2f} dB {s['L_etape3']['phase_deg']:.1f}°" if s["L_etape3"] else "")
              + f" | modèle étape 0 {s['modele_etape0']['mag_db']:+.2f} dB {s['modele_etape0']['phase_deg']:.1f}°")
    (ICI / "etape4a_controles_resultats.json").write_text(json.dumps(out, indent=1, ensure_ascii=False),
                                                         encoding="utf-8")


if __name__ == "__main__":
    main()
