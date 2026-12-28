"""Page de résultats autonome (images incluses) : python page.py -> resultats.html"""
import base64, json, pathlib, re, sys; sys.path.insert(0, "."); import chrono
I = pathlib.Path(__file__).parent; img = lambda n, a: f'<figure><img alt="{a}" src="data:image/png;base64,{base64.b64encode((I / "figures" / n).read_bytes()).decode()}"></figure>'
T = json.loads((I / "page_textes.json").read_text(encoding="utf-8"))
def bloc(b): return f'<section id="{b["id"]}"><h2>{b["titre"]}</h2><p class="v {b["etat"]}">{b["verdict"]}</p>' + "".join(img(*f) for f in b["figures"]) + "<ul>" + "".join(f"<li>{x}</li>" for x in b["points"]) + "</ul></section>"
temps = "".join(f"<tr><td>{n}</td><td>{m}</td></tr>" for n, m in T["temps"])
h = f"""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>KICAD-HT, étape 8</title><style>
body{{background:#0d0d0f;color:#e8e8ea;font:16px/1.55 system-ui,sans-serif;margin:0}}main{{max-width:1180px;margin:auto;padding:28px 20px 80px}}h1{{font-size:28px;margin:0 0 4px}}h2{{font-size:21px;margin:0 0 8px}}section{{margin-top:46px;border-top:1px solid #2a2a2e;padding-top:22px}}
figure{{margin:14px 0}}img{{width:100%;border-radius:6px;display:block}}ul{{padding-left:20px}}li{{margin:6px 0}}.s{{color:#a5a5ab}}.v{{padding:10px 14px;border-left:4px solid;background:#17171a;margin:0}}.ok{{border-color:#3fb27f}}.att{{border-color:#fbb315}}.ko{{border-color:#eb6263}}
table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;padding:7px 10px;border-bottom:1px solid #2a2a2e;vertical-align:top}}td:last-child{{font-variant-numeric:tabular-nums}}code{{background:#1d1d21;padding:1px 5px;border-radius:4px}}</style>
<main><h1>KICAD-HT, étape 8 : la carte dessinée, simulée</h1><p class="s">{T["chapeau"]}</p><section><h2>À retenir</h2><table>{"".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in T["retenir"])}</table></section>
{"".join(bloc(b) for b in T["blocs"])}<section><h2>Ce qui est supposé, et reste à mesurer</h2><ul>{"".join(f"<li>{x}</li>" for x in T["poses"])}</ul></section>
<section><h2>Temps passé</h2><table><tr><th>Étape</th><th>Durée</th></tr>{temps}</table></section></main></html>"""
(I / "resultats.html").write_text(h, encoding="utf-8"); print(len(h) // 1024, "ko")
