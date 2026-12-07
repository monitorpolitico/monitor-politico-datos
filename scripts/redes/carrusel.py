"""Genera un carrusel de Instagram (1080x1350) con la estética del Monitor político.

Uso: python carrusel.py entrada.json carpeta_salida
entrada.json: {"fecha": "Martes, 1 de diciembre", "portada": {...}, "claves": [...], "cierre": {...}}
"""
import asyncio, html, json, os, pathlib, sys
from playwright.async_api import async_playwright

AQUI = pathlib.Path(__file__).resolve().parent
FUENTE = (AQUI / "fuentes" / "AtkinsonHyperlegibleNext.ttf").as_uri()
CHROME = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None

IC = json.load(open(AQUI / "iconos.json"))
sys.path.insert(0, str(AQUI))
import grafico as GR
LOGO = ('<svg viewBox="0 0 34 22" aria-hidden="true"><path d="M3 20a14 14 0 0 1 28 0" fill="none" stroke="#13a89e" '
        'stroke-width="4" stroke-linecap="round"/><path d="M9 20a8 8 0 0 1 16 0" fill="none" stroke="#4c4acf" '
        'stroke-width="4" stroke-linecap="round"/><circle cx="17" cy="19" r="2.6" fill="#17191f"/></svg>')
e = html.escape

CSS = """
@font-face{font-family:'Atkinson Hyperlegible Next';src:url('FUENTE') format('truetype');font-weight:200 800}
*{box-sizing:border-box;margin:0;padding:0}
body{background:#888;font-family:'Atkinson Hyperlegible Next',sans-serif;color:#17191f}
.s{width:1080px;height:1350px;background:#fff;position:relative;overflow:hidden;display:flex;flex-direction:column;padding:72px 88px 64px}
.top{display:flex;align-items:center;justify-content:space-between;font-size:30px;font-weight:600}
.marca{display:flex;align-items:center;gap:14px}
.marca svg{width:58px;height:38px}
.num{color:#5a5f6b;font-weight:600;font-variant-numeric:tabular-nums}
.cuerpo{flex:1;display:flex;flex-direction:column;justify-content:center}
.ico{width:120px;height:120px;border-radius:30px;background:#ecebfc;display:grid;place-items:center;margin-bottom:40px}
.ico svg{width:72px;height:72px;fill:none;stroke:#3d3ab8;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.ico svg .b{fill:#13a89e;stroke:none}
.etq{font-size:32px;font-weight:600;color:#0a6f69;margin-bottom:18px}
h1{font-size:90px;line-height:1.05;font-weight:800;letter-spacing:-.02em;text-wrap:balance}
h2{font-size:76px;line-height:1.08;font-weight:800;letter-spacing:-.015em;text-wrap:balance}
.txt{font-size:42px;line-height:1.36;margin-top:30px;color:#2b2f3a}
.claro{margin-top:40px;background:#e0f4f1;border-radius:28px;padding:30px 36px;font-size:38px;line-height:1.34}
.claro b{color:#0a6f69}
.lista{list-style:none;margin-top:34px;display:grid;gap:22px}
.lista li{position:relative;padding-left:52px;font-size:42px;line-height:1.3}
.lista li::before{content:"";position:absolute;left:4px;top:.42em;width:24px;height:24px;border-radius:50%;background:#13a89e;box-shadow:0 0 0 7px #e0f4f1}
.pie{display:flex;justify-content:space-between;align-items:center;font-size:28px;color:#5a5f6b}
/* portada */
.port{background:#fff}
.port .fecha{display:inline-block;font-size:34px;font-weight:700;color:#3d3ab8;background:#ecebfc;border-radius:99px;padding:10px 26px;margin-bottom:36px;align-self:flex-start}
.port .sub{font-size:44px;line-height:1.3;margin-top:36px;color:#2b2f3a;max-width:820px}
.arcos{position:absolute;right:-150px;bottom:-60px;width:760px;height:492px}
.port .cuerpo{justify-content:flex-start;padding-top:120px}
.desliza{font-size:32px;font-weight:700;color:#0a6f69;position:relative}
.port.con-graf .cuerpo{flex:0 0 auto;padding-top:56px}
.port.con-graf .pie{margin-top:28px}
.port.con-img .cuerpo{padding-top:36px}.port.con-img h1{font-size:72px}.port.con-img .fecha{margin-bottom:24px}
.port.con-img .sub{font-size:36px;margin-top:20px}
.port.con-fondo{--bg:#fff}.port.con-fondo.v-color{--bg:#e0f4f1}.port.con-fondo.v-oscuro{--bg:#17191f}
.port.con-fondo .top,.port.con-fondo .cuerpo,.port.con-fondo .pie{position:relative;z-index:1}
.port.con-fondo .cuerpo{justify-content:flex-end;padding-top:0}
.port.con-fondo h1{font-size:80px}
.port.con-fondo .fecha{margin-bottom:28px}.port.con-fondo .sub{margin-top:28px}.port.con-fondo .pie{margin-top:28px}
.port.v-color{background:#e0f4f1}.port.v-color .fecha{background:#fff}
.port.v-color .arcos{left:-150px;right:auto}
.port.v-oscuro{background:#17191f;color:#fff}.port.v-oscuro .top{color:#fff}.port.v-oscuro .num{color:#a3a9b6}
.port.v-oscuro .fecha{background:#2b2f3a;color:#a9a8ff}.port.v-oscuro .sub{color:#dfe1e7}.port.v-oscuro .desliza{color:#4fd6cb}
/* cierre */
.cierre{background:#17191f;color:#fff}
.cierre .top{color:#fff}.cierre .num{color:#a3a9b6}
.cierre h2{color:#fff}
.cierre .txt{color:#dfe1e7}
.cierre .web{margin-top:44px;font-size:40px;font-weight:700;color:#4fd6cb}
.cierre .aviso{margin-top:auto;font-size:30px;line-height:1.4;color:#a3a9b6;border-top:2px solid #2b2f3a;padding-top:28px}
"""


def top(n, total, oscuro=False):
    logo = LOGO.replace('#17191f', '#ffffff') if oscuro else LOGO
    return f'<div class="top"><span class="marca">{logo}Monitor político</span><span class="num">{n}/{total}</span></div>'


def pagina(d):
    total = len(d["claves"]) + 2
    p = d["portada"]
    var = d.get("variante", "claro")
    arcos = {"claro": ("#c8ebe6", "#dddcf9"), "color": ("#ffffff", "#c8ebe6"), "oscuro": ("#0a6f69", "#3d3ab8")}[var]
    g = p.get("grafico")
    fondo = GR.fondo(g) if GR.es_fondo(g) else ""
    if fondo:
        g = None
    deco = GR.grafico(g, var) if g else "" if fondo else (f'''<svg class="arcos" viewBox="0 0 34 22"><path d="M3 20a14 14 0 0 1 28 0" fill="none" stroke="{arcos[0]}" stroke-width="3.6" stroke-linecap="round"/><path d="M9 20a8 8 0 0 1 16 0" fill="none" stroke="{arcos[1]}" stroke-width="3.6" stroke-linecap="round"/></svg>''')
    out = [f'''<section class="s port v-{var}{" con-graf" if g else ""}{" con-img" if g and g.get("tipo") == "imagen" else ""}{" con-fondo" if fondo else ""}">{fondo}{top(1, total, var == "oscuro")}<div class="cuerpo"><span class="fecha">{e(d["fecha"])}</span>
<h1>{e(p["titular"])}</h1><p class="sub">{e(p["sub"])}</p></div>
{deco}
<div class="pie"><span class="desliza">Desliza para verlo</span></div></section>''']
    for i, c in enumerate(d["claves"], start=2):
        claro = f'<p class="claro"><b>{e(c.get("claro_t","Qué significa"))}:</b> {e(c["claro"])}</p>' if c.get("claro") else ""
        lista = ('<ul class="lista">' + "".join(f"<li>{e(x)}</li>" for x in c["lista"]) + "</ul>") if c.get("lista") else ""
        txt = f'<p class="txt">{e(c["txt"])}</p>' if c.get("txt") else ""
        fuente = f'<span>Fuente: {e(c["fuente"])}</span>' if c.get("fuente") else "<span></span>"
        out.append(f'''<section class="s">{top(i, total)}<div class="cuerpo"><div class="ico"><svg viewBox="0 0 24 24">{IC.get(c["icono"], IC["documento"])}</svg></div>
<p class="etq">{e(c["etq"])}</p><h2>{e(c["titular"])}</h2>{txt}{lista}{claro}</div>
<div class="pie">{fuente}</div></section>''')
    ci = d["cierre"]
    out.append(f'''<section class="s cierre">{top(total, total, True)}<div class="cuerpo" style="justify-content:flex-start;padding-top:140px">
<h2>{e(ci["titular"])}</h2><p class="txt">{e(ci["txt"])}</p><p class="web">{e(ci["web"])}</p></div>
<p class="aviso">{e(ci["aviso"])}</p></section>''')
    return f'<!doctype html><html lang="es"><meta charset="utf-8"><style>{CSS.replace("FUENTE", FUENTE)}{GR.CSS}</style><body>{"".join(out)}</body></html>'


async def render(entrada, salida, prefijo=None):
    d = json.load(open(entrada))
    if prefijo:
        d["prefijo"] = prefijo
    salida = pathlib.Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    (salida / "carrusel.html").write_text(pagina(d))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)
        pg = await b.new_page(viewport={"width": 1080, "height": 1350})
        await pg.goto((salida / "carrusel.html").resolve().as_uri())
        await pg.evaluate("document.fonts.ready")
        slides = pg.locator("section.s")
        n = await slides.count()
        desborde = await pg.evaluate("""[...document.querySelectorAll('section.s')].map((s,i)=>{const c=s.querySelector('.cuerpo'),p=s.querySelector('.pie,.aviso');const g=s.querySelector('.graf');const fin=Math.max(...[...c.children].map(x=>x.getBoundingClientRect().bottom));const lim=g?g.getBoundingClientRect().top:(p?p.getBoundingClientRect().top:s.getBoundingClientRect().bottom);const sb=s.getBoundingClientRect().bottom;return (fin>lim||(g&&g.getBoundingClientRect().height<290)||(p&&p.getBoundingClientRect().bottom>sb-40))?i+1:0}).filter(Boolean)""")
        if desborde:
            raise SystemExit(f"Texto demasiado largo en las imágenes {desborde}: acórtalo.")
        for i in range(n):
            await slides.nth(i).screenshot(path=str(salida / f"{d.get('prefijo','carrusel')}-{i+1:02d}.png"))
        await b.close()
    print("ok", n)


if __name__ == "__main__":
    asyncio.run(render(sys.argv[1], sys.argv[2]))
