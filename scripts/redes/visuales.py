"""Gráficos animados para las pantallas del vídeo de redes (los usa video.py; el carrusel no).

Cada clave puede llevar un campo opcional "visual"; si no lo lleva, el vídeo pone su icono en grande y dibujándose.
Tipos:
  {"tipo": "votos", "id": "131-2"}                    marcador de una votación de docs/datos/votaciones-xv.json:
        síes y noes contando hacia arriba, barra que se llena y los partidos del lado que se pide.
        Opcionales: "lado" ("no" por defecto, o "si": qué partidos se listan), "rotulos" {"si": "...", "no": "..."},
        "quien" (texto encima de los partidos, por defecto “Votaron no”).
  {"tipo": "cambio", "antes": "Sí", "despues": "No", "antes_t": "PP, 2025", "despues_t": "PP, 2026", "nota": "...", "tachar": true}
        una caja que se tacha, una flecha que se dibuja y otra caja que aparece.
  {"tipo": "retrato", "id": "feijoo"}                 retrato ilustrado (scripts/redes/retratos.json) con su nombre.
  {"tipo": "icono", "id": "vivienda"}                 un icono de iconos.json en grande (es lo que sale por defecto).
Todo se anima con CSS (animaciones que video.py avanza fotograma a fotograma), así que el resultado es siempre el mismo.
"""
import html, json, pathlib, re

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent
IC = json.load(open(AQUI / "iconos.json"))
RETRATOS = json.load(open(AQUI / "retratos.json"))
e = html.escape
_VX = None
LIM = {"antes": 18, "despues": 18, "antes_t": 26, "despues_t": 26, "nota": 70, "quien": 30, "rotulo": 24}

CSS = """
@property --n{syntax:'<integer>';inherits:false;initial-value:0}
.amb{position:absolute;inset:0;overflow:hidden;z-index:0;pointer-events:none}
.amb i{position:absolute;border-radius:50%;filter:blur(10px)}
.amb i:nth-child(1){width:980px;height:980px;left:-420px;top:820px;background:radial-gradient(circle,#dff4f1 0,rgba(223,244,241,0) 68%);animation:deriva1 9s ease-in-out infinite alternate}
.amb i:nth-child(2){width:860px;height:860px;right:-380px;top:-160px;background:radial-gradient(circle,#ecebfc 0,rgba(236,235,252,0) 68%);animation:deriva2 11s ease-in-out infinite alternate}
.osc .amb i:nth-child(1){background:radial-gradient(circle,rgba(79,214,203,.16) 0,rgba(79,214,203,0) 68%)}
.osc .amb i:nth-child(2){background:radial-gradient(circle,rgba(169,168,255,.14) 0,rgba(169,168,255,0) 68%)}
@keyframes deriva1{from{transform:translate(0,0) scale(1)}to{transform:translate(260px,-220px) scale(1.18)}}
@keyframes deriva2{from{transform:translate(0,0) scale(1.1)}to{transform:translate(-240px,260px) scale(.92)}}
.barras,.marca,.cuerpo,.vis{position:relative;z-index:1}
.s.con-vis .cuerpo{margin-top:60px}
.s.con-vis h2{font-size:80px}
.s.con-vis .txt{font-size:46px;margin-top:26px}
.s.con-vis .claro{font-size:44px;margin-top:30px;padding:28px 36px}
.s.con-vis .claro b{font-size:32px}
.s.con-vis .fuente{margin-top:22px;font-size:28px}
.w{opacity:.2;animation:palabra .3s ease-out both}
@keyframes palabra{from{opacity:.2}to{opacity:1}}
.traza [pathLength]{stroke-dasharray:1;stroke-dashoffset:1;animation:traza 1.3s cubic-bezier(.4,0,.2,1) both}
.traza .b{opacity:0;animation:aparece2 .6s ease-out both}
@keyframes traza{to{stroke-dashoffset:0}}
@keyframes aparece2{to{opacity:1}}
.pt{transform-box:fill-box;transform-origin:center;animation:punto .28s ease-out both}
@keyframes punto{from{opacity:0;transform:scale(.2)}to{opacity:1;transform:none}}
.vis{flex:1 1 0;min-height:300px;max-height:560px;margin:34px 0 340px;container-type:size;position:relative}
.vis.vacio{display:none}
/* icono grande */
.ico-gr{display:flex;align-items:center;justify-content:flex-end}
.ico-gr .flota{height:92cqh;aspect-ratio:1;display:grid;place-items:center;border-radius:28%;background:#ecebfc;animation:flota 3.2s ease-in-out infinite alternate}
.ico-gr svg{width:62%;height:62%;fill:none;stroke:#3d3ab8;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.ico-gr svg .b{fill:#13a89e;stroke:none}
@keyframes flota{from{transform:translateY(-2.5cqh) rotate(-2deg)}to{transform:translateY(2.5cqh) rotate(2deg)}}
/* votos */
.vv{display:flex;flex-direction:column;justify-content:flex-end;height:100%;gap:4cqh}
.vv-fila{display:flex;justify-content:space-between;align-items:flex-end}
.vv-lado{display:flex;flex-direction:column;line-height:1}
.vv-lado.no{align-items:flex-end;text-align:right}
.vv-num{font-size:max(27cqh,96px);font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums;counter-reset:n var(--n);
  animation-duration:1.5s;animation-timing-function:cubic-bezier(.2,.7,.2,1);animation-fill-mode:both;animation-delay:.5s}
.vv-num::after{content:counter(n)}
.vv-lado.si .vv-num{color:#0a6f69}.vv-lado.no .vv-num{color:#17191f}
.vv-lado span{font-size:max(7.5cqh,30px);font-weight:700;color:#5a5f6b;margin-top:1.5cqh}
.vv-barra{display:flex;height:max(7cqh,26px);border-radius:99px;overflow:hidden;gap:.8cqh;background:#e6e8ee}
.vv-barra i{display:block;height:100%;animation:barra 1.5s cubic-bezier(.2,.7,.2,1) .5s both}
.vv-barra i.si{background:#13a89e;transform-origin:left}.vv-barra i.no{background:#17191f;transform-origin:right}
.vv-barra i.ab{background:#a9a8ff}
@keyframes barra{from{transform:scaleX(0)}to{transform:none}}
.vv-quien{font-size:max(7cqh,30px);font-weight:700;color:#5a5f6b;margin-top:1cqh}
.vv-chips{display:flex;flex-wrap:wrap;gap:max(2.4cqh,12px)}
.chip{display:inline-flex;align-items:center;gap:12px;font-size:max(8.5cqh,36px);font-weight:800;background:#fff;border-radius:99px;padding:10px 24px 10px 16px;
  box-shadow:0 .6cqh 2.4cqh rgba(23,25,31,.12);opacity:0;animation:chip .45s cubic-bezier(.2,.9,.3,1.3) both}
.chip i{width:max(4.6cqh,20px);height:max(4.6cqh,20px);border-radius:50%;display:block}
.chip b{font-weight:600;color:#5a5f6b}
@keyframes chip{from{opacity:0;transform:translateY(4cqh) scale(.85)}to{opacity:1;transform:none}}
/* cambio */
.cb{display:flex;flex-direction:column;justify-content:center;height:100%;gap:4cqh}
.cb-fila{display:flex;align-items:center;gap:3cqh}
.cb-caja{position:relative;flex:1;border-radius:max(6cqh,26px);padding:max(5cqh,24px);display:flex;flex-direction:column;gap:1.5cqh;min-width:0}
.cb-caja small{font-size:max(7.5cqh,30px);font-weight:700;color:#5a5f6b}
.cb-caja b{font-size:max(19cqh,76px);font-weight:800;line-height:1;letter-spacing:-.02em}
.cb-caja b.medio{font-size:max(13cqh,62px)}
.cb-caja b.largo{font-size:max(10cqh,48px);line-height:1.05}
.cb-caja.antes{background:#eef0f4;animation:entra .5s ease-out .3s both}
.cb-caja.antes b{color:#5a5f6b}
.cb-caja.despues{background:#e0f4f1;animation:pop .55s cubic-bezier(.2,.9,.3,1.4) 2.1s both}
.cb-caja.despues b{color:#0a6f69}
.cb-caja .tacha{position:absolute;left:20px;right:20px;top:62%;height:max(2.2cqh,9px);border-radius:9px;background:#e0453a;transform-origin:left;animation:barra .5s ease-out 1.3s both}
.cb-flecha{width:max(16cqh,64px);flex:none;fill:none;stroke:#3d3ab8;stroke-width:6;stroke-linecap:round;stroke-linejoin:round}
.cb-flecha path{stroke-dasharray:1;stroke-dashoffset:1;animation:traza .5s ease-out 1.7s both}
.cb-nota{font-size:max(7.5cqh,32px);line-height:1.3;color:#2b2f3a;animation:entra .5s ease-out 2.5s both}
@keyframes entra{from{opacity:0;transform:translateY(4cqh)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0;transform:scale(.6)}to{opacity:1;transform:none}}
/* retrato */
.rt{display:flex;align-items:center;gap:6cqh;height:100%}
.rt-marco{height:88cqh;aspect-ratio:1;border-radius:50%;overflow:hidden;flex:none;box-shadow:0 0 0 2.4cqh #e0f4f1,0 0 0 3.4cqh #13a89e;animation:pop .6s cubic-bezier(.2,.9,.3,1.3) .3s both}
.rt-marco img{width:100%;height:100%;object-fit:cover;object-position:50% 20%;animation:zoom 9s linear both}
@keyframes zoom{from{transform:scale(1)}to{transform:scale(1.14)}}
.rt-txt{display:flex;flex-direction:column;gap:2cqh;animation:entra .5s ease-out .7s both}
.rt-txt b{font-size:10cqh;font-weight:800;line-height:1.05}
.rt-txt span{font-size:6.5cqh;color:#5a5f6b}
.rt-comillas{font-size:40cqh;line-height:.6;color:#13a89e;font-weight:800;height:18cqh}
"""


def votaciones():
    global _VX
    if _VX is None:
        _VX = json.load(open(RAIZ / "docs" / "datos" / "votaciones-xv.json"))
    return _VX


def votacion(id_):
    """(totales [si, no, abst, nv], {id_partido: (nombre, color, [si, no, abst, nv])}) de una votación de la XV legislatura."""
    vx = votaciones()
    a = next((x for x in vx["votos"] if x[0] == id_), None)
    if a is None:
        return None
    grupos = {p["id"]: (p["n"], p["c"], g) for p, g in zip(vx["partidos"], a[7] or []) if g}
    return a[6], grupos


def traza(svg_interior):
    """Añade pathLength="1" a cada trazo para poder dibujarlo con CSS (los rellenos .b solo aparecen)."""
    return re.sub(r'<(path|circle|rect|line|polyline|ellipse)(?![^>]*class="b")', r'<\1 pathLength="1"', svg_interior)


def con_retrasos(svg_interior, inicio, paso, clase="traza"):
    """Escalona la animación de cada trazo del icono."""
    k = [0]

    def f(m):
        t = inicio + paso * k[0]
        k[0] += 1
        return f'{m.group(0)} style="animation-delay:{t:.2f}s"'
    return re.sub(r'<(?:path|circle|rect|line|polyline|ellipse)\b', f, svg_interior)


def icono(nombre, inicio=0.4):
    svg = con_retrasos(traza(IC.get(nombre, IC["documento"])), inicio, 0.35)
    return f'<div class="ico-gr"><div class="flota"><svg class="traza" viewBox="0 0 24 24">{svg}</svg></div></div>'


def votos(v):
    r = votacion(v["id"])
    if r is None:
        return ""
    tot, grupos = r
    si, no, ab = tot[0], tot[1], tot[2]
    lado = 1 if v.get("lado", "no") == "no" else 0
    rot = {"si": "Sí", "no": "No", **(v.get("rotulos") or {})}
    lista = sorted(((n, c, g[lado]) for n, c, g in grupos.values() if g[lado] > max(g[1 - lado], g[2])), key=lambda x: -x[2])[:6]
    quien = v.get("quien") or ("Votaron no" if lado == 1 else "Votaron sí")
    chips = "".join(f'<span class="chip" style="animation-delay:{1.9 + 0.32 * k:.2f}s"><i style="background:{e(c)}"></i>{e(n)} <b>{x}</b></span>'
                    for k, (n, c, x) in enumerate(lista))
    claves = f"@keyframes n{si}{{from{{--n:0}}to{{--n:{si}}}}}@keyframes n{no}{{from{{--n:0}}to{{--n:{no}}}}}"
    return (f'<style>{claves}</style><div class="vv">'
            f'<div class="vv-fila"><div class="vv-lado si"><b class="vv-num" style="animation-name:n{si}"></b><span>{e(rot["si"])}</span></div>'
            f'<div class="vv-lado no"><b class="vv-num" style="animation-name:n{no}"></b><span>{e(rot["no"])}</span></div></div>'
            f'<div class="vv-barra"><i class="si" style="flex:{si}"></i>' + (f'<i class="ab" style="flex:{ab}"></i>' if ab else "")
            + f'<i class="no" style="flex:{no}"></i></div>'
            f'<p class="vv-quien a" style="animation-delay:1.7s">{e(quien)}</p><div class="vv-chips">{chips}</div></div>')


def cambio(v):
    tacha = '<i class="tacha"></i>' if v.get("tachar", True) else ""
    nota = f'<p class="cb-nota">{e(v["nota"])}</p>' if v.get("nota") else ""
    largo = max(len(v["antes"]), len(v["despues"]))
    tam = "" if largo <= 5 else "medio" if largo <= 8 else "largo"   # las dos cajas con el mismo tamaño de letra
    return (f'<div class="cb"><div class="cb-fila">'
            f'<div class="cb-caja antes"><small>{e(v.get("antes_t", ""))}</small><b class="{tam}">{e(v["antes"])}</b>{tacha}</div>'
            f'<svg class="cb-flecha" viewBox="0 0 60 40"><path pathLength="1" d="M4 20h48M38 6l14 14-14 14"/></svg>'
            f'<div class="cb-caja despues"><small>{e(v.get("despues_t", ""))}</small><b class="{tam}">{e(v["despues"])}</b></div>'
            f'</div>{nota}</div>')


def retrato(v):
    r = RETRATOS[v["id"]]
    src = (AQUI / "retratos" / r["archivo"]).resolve().as_uri()
    return (f'<div class="rt"><div class="rt-marco"><img src="{src}" alt=""></div>'
            f'<div class="rt-txt"><p class="rt-comillas">“</p><b>{e(r["nombre"])}</b><span>Ilustración hecha con IA</span></div></div>')


def visual(c):
    """HTML del gráfico animado de una clave (el suyo o, si no trae, su icono en grande)."""
    v = c.get("visual") or {"tipo": "icono", "id": c.get("icono")}
    t = v.get("tipo")
    cuerpo = {"votos": votos, "cambio": cambio, "retrato": retrato}.get(t)
    html_v = cuerpo(v) if cuerpo else icono(v.get("id") or c.get("icono"))
    return f'<div class="vis vis-{e(t or "icono")}">{html_v}</div>'


def hemiciclo_animado(html_graf, inicio=0.6, total=1.6):
    """Los escaños del hemiciclo aparecen uno a uno, en el orden en que se dibujan (sí, abstención, no)."""
    n = html_graf.count("<circle ")
    if not n:
        return html_graf
    k = [0]

    def f(_):
        t = inicio + total * k[0] / n
        k[0] += 1
        return f'<circle class="pt" style="animation-delay:{t:.3f}s" '
    return re.sub(r"<circle ", f, html_graf)


def palabras(texto, inicio, fin, clase=""):
    """Texto partido en palabras que se van encendiendo de inicio a fin (segundos), al ritmo de la voz."""
    ws = str(texto).split()
    if not ws:
        return ""
    paso = max(0.0, fin - inicio) / max(1, len(ws))
    return " ".join(f'<span class="w" style="animation-delay:{inicio + paso * k:.2f}s">{e(w)}</span>' for k, w in enumerate(ws))


def valida(v, i):
    """Errores del campo visual de la clave i."""
    if not v:
        return []
    t = v.get("tipo")
    err = []
    if t == "votos":
        try:
            if votacion(v.get("id", "")) is None:
                err.append(f"clave {i}: visual votos, no existe la votación {v.get('id')} en votaciones-xv.json")
        except FileNotFoundError:
            pass
        if v.get("lado", "no") not in ("si", "no"):
            err.append(f"clave {i}: visual votos, lado tiene que ser “si” o “no”")
        for k, x in (v.get("rotulos") or {}).items():
            if k not in ("si", "no") or len(x) > LIM["rotulo"]:
                err.append(f"clave {i}: visual votos, rotulos solo “si” y “no”, de {LIM['rotulo']} caracteres como mucho")
        if len(v.get("quien", "")) > LIM["quien"]:
            err.append(f"clave {i}: visual votos, quien demasiado largo")
    elif t == "cambio":
        for k in ("antes", "despues"):
            if not v.get(k):
                err.append(f"clave {i}: visual cambio, falta {k}")
        for k in ("antes", "despues", "antes_t", "despues_t", "nota"):
            if len(v.get(k, "")) > LIM[k]:
                err.append(f"clave {i}: visual cambio, {k} demasiado largo (máx. {LIM[k]})")
    elif t == "retrato":
        if v.get("id") not in RETRATOS:
            err.append(f"clave {i}: visual retrato, id tiene que ser uno de {sorted(RETRATOS)}")
    elif t == "icono":
        if v.get("id") not in IC:
            err.append(f"clave {i}: visual icono, no existe {v.get('id')}")
    else:
        err.append(f"clave {i}: visual, tipo tiene que ser votos, cambio, retrato o icono")
    return err
