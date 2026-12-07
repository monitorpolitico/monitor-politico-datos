"""Vídeo vertical (1080x1920, 30 fps) para TikTok / Reels con la estética del Monitor político.

Uso: python video.py entrada.json salida.mp4 [--muestras]
Usa el mismo JSON que el carrusel. El vídeo es más corto que el carrusel: un solo tema, entre 15 y 25 segundos.
El bloque opcional “video” del spec decide qué sale (ver README, “Redes sociales”):
  busqueda   frase que alguien escribiría en el buscador; va en la primera pantalla, visible desde el primer fotograma
  gancho     sustituye a portada.titular en el vídeo
  sub        sustituye a portada.sub en el vídeo
  claves     lista de claves (1 = la primera) o "todas"; por defecto [1]
  breve      true: de cada clave solo el titular y la fuente (para series de cifras)
  completo   true: de cada clave, txt y “Qué significa” (por defecto solo “Qué significa”, o txt si no lo hay)
  compartir  frase final para animar a compartir (“Mándaselo a quien vive de alquiler”)
  maximo     segundos como mucho (por defecto 28; hasta 60) para piezas propias más largas que el vídeo diario
  voz        false: vídeo sin locución aunque esté activada en locucion.json
  narracion  lista opcional con lo que dice la voz en cada pantalla (portada, cada clave, cierre); si no está, se lee lo que sale escrito
Con locución (scripts/redes/locucion.py), cada pantalla dura lo que dura su audio.
"""
import asyncio, html, json, os, pathlib, subprocess, sys

AQUI = pathlib.Path(__file__).resolve().parent
FUENTE = (AQUI / "fuentes" / "AtkinsonHyperlegibleNext.ttf").as_uri()
CHROME = "/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None

IC = json.load(open(AQUI / "iconos.json"))
sys.path.insert(0, str(AQUI))
import grafico as GR
import visuales as VS
LOGO = ('<svg viewBox="0 0 34 22"><path d="M3 20a14 14 0 0 1 28 0" fill="none" stroke="#13a89e" stroke-width="4" '
        'stroke-linecap="round"/><path d="M9 20a8 8 0 0 1 16 0" fill="none" stroke="#4c4acf" stroke-width="4" '
        'stroke-linecap="round"/><circle cx="17" cy="19" r="2.6" fill="{c}"/></svg>')
e = html.escape
FPS = 30
W, H = 1080, 1920
LECTURA = 4.0      # palabras por segundo que da tiempo a leer en pantalla
OBJETIVO = 25.0    # duración máxima recomendada (s)
MAXIMO = 28.0      # por encima, se quitan claves del final
DUR_CIERRE = 3.5
VOZ = json.load(open(pathlib.Path(__file__).resolve().parent / "locucion.json"))
HABLA = VOZ.get("palabras_por_segundo", 2.4) * VOZ.get("tempo", 1.0)   # palabras por segundo de la voz, para estimar
PRE = {"portada": 0.2, "clave": 0.4, "cierre": 0.15}   # silencio antes de que empiece a hablar (s)
POST = 0.5                                             # silencio al terminar cada pantalla (s)
MIN_VOZ = {"portada": 2.5, "clave": 3.0, "cierre": 3.0}

CSS = """
@font-face{font-family:'Atkinson Hyperlegible Next';src:url('FUENTE') format('truetype');font-weight:200 800}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;overflow:hidden}
body{font-family:'Atkinson Hyperlegible Next',sans-serif;color:#17191f;background:#fff}
.s{position:absolute;inset:0;padding:150px 90px 0 90px;display:flex;flex-direction:column}
.barras{display:flex;gap:10px;margin-bottom:44px}
.barras i{flex:1;height:8px;border-radius:4px;background:#e6e8ee;overflow:hidden;position:relative}
.barras i.hecha{background:#13a89e}
.barras i.ahora::after{content:"";position:absolute;inset:0;background:#13a89e;transform-origin:left;animation:llena var(--dur) linear both}
@keyframes llena{from{transform:scaleX(0)}to{transform:scaleX(1)}}
.marca{display:flex;align-items:center;gap:16px;font-size:36px;font-weight:600}
.marca svg{width:66px;height:43px}
.cuerpo{margin-top:100px;max-width:820px}
.a{opacity:0;animation:sube .55s cubic-bezier(.2,.7,.2,1) both}
@keyframes sube{from{opacity:0;transform:translateY(36px)}to{opacity:1;transform:none}}
.ico{width:140px;height:140px;border-radius:36px;background:#ecebfc;display:grid;place-items:center;margin-bottom:46px}
.ico svg{width:84px;height:84px;fill:none;stroke:#3d3ab8;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.ico svg .b{fill:#13a89e;stroke:none}
.etq{font-size:38px;font-weight:700;color:#0a6f69;margin-bottom:20px}
h1{font-size:104px;line-height:1.04;font-weight:800;letter-spacing:-.02em;text-wrap:balance}
h2{font-size:92px;line-height:1.06;font-weight:800;letter-spacing:-.015em;text-wrap:balance}
.txt{font-size:52px;line-height:1.34;margin-top:36px;color:#2b2f3a}
.claro{margin-top:48px;background:#e0f4f1;border-radius:32px;padding:34px 40px;font-size:48px;line-height:1.32}
.claro b{color:#0a6f69;display:block;font-size:36px;margin-bottom:8px}
.lista{list-style:none;margin-top:40px;display:grid;gap:28px}
.lista li{position:relative;padding-left:60px;font-size:52px;line-height:1.28}
.lista li::before{content:"";position:absolute;left:4px;top:.4em;width:28px;height:28px;border-radius:50%;background:#13a89e;box-shadow:0 0 0 8px #e0f4f1}
.fuente{margin-top:36px;font-size:32px;color:#5a5f6b}
.fecha{display:inline-block;font-size:42px;font-weight:700;color:#3d3ab8;background:#ecebfc;border-radius:99px;padding:12px 30px;margin-bottom:44px}
.busca{display:inline-flex;align-items:center;gap:16px;font-size:46px;font-weight:800;color:#3d3ab8;background:#ecebfc;border-radius:99px;padding:14px 34px 14px 26px;margin-bottom:44px;max-width:100%}
.busca svg{width:50px;height:50px;flex:none;fill:none;stroke:#3d3ab8;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
.busca svg .b{fill:#13a89e;stroke:none}
.sub{font-size:54px;line-height:1.3;margin-top:44px;color:#2b2f3a}
.arcos{position:absolute;right:-170px;bottom:120px;width:860px;height:556px;opacity:0;animation:aparece 1.2s ease-out .6s both}
.vgraf{position:relative;flex:0 0 360px;margin-top:64px;opacity:0;animation:aparece 1s ease-out 1.4s both}
.vgraf .graf{position:absolute;inset:0;margin:0;min-height:0}
h1.h1img{font-size:84px}
.vgraf.vimg{flex:1 1 0;min-height:340px;margin-top:48px;margin-bottom:330px;animation-delay:.3s}
.s.con-fondo{--bg:#fff}
.s.con-fondo .barras,.s.con-fondo .marca,.s.con-fondo .cuerpo{position:relative;z-index:1}
.s.con-fondo .fondo{z-index:0;top:230px}
.s.con-fondo .cuerpo{margin-top:auto;margin-bottom:400px}
.s.con-fondo .fondo{animation:aparece 1.2s ease-out .2s both}
@keyframes aparece{from{opacity:0;transform:translateY(60px)}to{opacity:1;transform:none}}
.osc{background:#17191f;color:#fff}
.osc .marca{color:#fff}.osc .barras i{background:#2b2f3a}.osc .barras i.hecha,.osc .barras i.ahora::after{background:#4fd6cb}
.osc h2{color:#fff}.osc .txt{color:#dfe1e7}
.web{margin-top:56px;font-size:52px;font-weight:800;color:#4fd6cb}
.aviso{margin-top:70px;font-size:36px;line-height:1.4;color:#a3a9b6}
"""


def barras(i, total, dur):
    return '<div class="barras">' + "".join(
        f'<i class="{"hecha" if k < i else "ahora" if k == i else ""}" style="--dur:{dur}s"></i>' for k in range(total)) + "</div>"


def palabras(*textos):
    return sum(len(str(t).split()) for t in textos if t)


def opciones(d):
    return d.get("video") or {}


def seleccion(d):
    """Índices (desde 1) de las claves que salen en el vídeo."""
    sel = opciones(d).get("claves", [1])
    return list(range(1, len(d["claves"]) + 1)) if sel == "todas" else list(sel)


def textos_clave(c, v):
    """Qué se ve de una clave en el vídeo, además de etiqueta, titular y fuente: (txt, lista, claro)."""
    if v.get("breve"):
        return None, None, None
    if v.get("completo") or not c.get("claro"):
        return c.get("txt"), c.get("lista"), c.get("claro") if v.get("completo") else None
    return None, None, c["claro"]


def dur_clave(c, v):
    txt, lista, claro = textos_clave(c, v)
    if v.get("breve"):
        return round(min(4.5, max(2.5, 1.0 + palabras(c["titular"]) / LECTURA)), 2)
    extra = 0.45 * len(lista) if lista else 0
    return round(min(8.5, max(3.0, 1.0 + extra + palabras(c["titular"], txt, claro, *(lista or [])) / LECTURA)), 2)


def con_voz(d):
    """¿Lleva locución este vídeo? (locucion.json activa y el spec no la quita con video.voz = false)."""
    return bool(VOZ.get("activa")) and opciones(d).get("voz", True) is not False


def frase(t):
    t = str(t).strip()
    return t if not t or t[-1] in ".!?…" else t + "."


def texto_escena(d, tipo, c):
    """Lo que dice la voz en una pantalla si el spec no trae “narracion”: lo mismo que sale escrito, sin la fuente."""
    v = opciones(d)
    if tipo == "portada":
        return frase(v.get("gancho") or d["portada"]["titular"])
    if tipo == "clave":
        txt, lista, claro = textos_clave(c, v)
        return " ".join(frase(x) for x in [c["titular"], txt, *(lista or []), claro] if x)
    ci = d["cierre"]
    partes = [v.get("compartir") or ci["titular"]]
    if " " in ci.get("web", ""):   # “Enlace en la biografía” se lee; una dirección web, no
        partes.append(ci["web"])
    return " ".join(frase(x) for x in partes)


def narracion(d, lista):
    """Texto de la voz para cada escena de lista (sin recortar o recortada por el final, como hace escenas())."""
    pedida = opciones(d).get("narracion")
    usar = isinstance(pedida, list) and len(pedida) == len(seleccion(d)) + 2
    return [(pedida[-1] if t == "cierre" else pedida[i]) if usar else texto_escena(d, t, c)
            for i, (t, c, *_) in enumerate(lista)]


def dur_voz(tipo, texto):
    """Duración estimada de una pantalla con locución (la real la da el audio)."""
    return round(max(MIN_VOZ[tipo], PRE[tipo] + palabras(texto) / HABLA + POST), 2)


def escenas(d, voz=None):
    """Lista de escenas del vídeo [(tipo, clave, duración)], recortada para no pasar de MAXIMO segundos.
    voz: True/False para estimar con o sin locución; por defecto, según con_voz(d)."""
    if voz is None:
        voz = con_voz(d)
    v, p = opciones(d), d["portada"]
    portada = ("portada", None, round(min(5.0, max(3.0, 1.0 + palabras(v.get("gancho") or p["titular"], v.get("sub") or p["sub"]) / LECTURA)), 2))
    claves = [("clave", d["claves"][i - 1], dur_clave(d["claves"][i - 1], v)) for i in seleccion(d)]
    cierre = ("cierre", None, DUR_CIERRE)
    if voz:
        todo = [portada] + claves + [cierre]
        todo = [(t, c, dur_voz(t, x)) for (t, c, _), x in zip(todo, narracion(d, todo))]
        portada, claves, cierre = todo[0], todo[1:-1], todo[-1]
    while len(claves) > 1 and portada[2] + sum(x[2] for x in claves) + cierre[2] > maximo(d):
        claves.pop()
    lista = [portada] + claves + [cierre]
    fijas = d.get("duraciones")
    if fijas and len(fijas) == len(lista):
        lista = [(t, c, f) for (t, c, _), f in zip(lista, fijas)]
    return lista


def maximo(d):
    """Duración máxima del vídeo: MAXIMO, o video.maximo (hasta 60 s) para piezas propias más largas."""
    m = opciones(d).get("maximo")
    return min(60.0, float(m)) if isinstance(m, (int, float)) and m > 0 else MAXIMO


def objetivo(d):
    """Duración recomendada: OBJETIVO, o video.maximo si la pieza lo fija."""
    return maximo(d) if opciones(d).get("maximo") else OBJETIVO


def duracion(d):
    return round(sum(x[2] for x in escenas(d)), 1)


def grafico_portada(g):
    """Gráfico de la portada del vídeo; el hemiciclo se llena escaño a escaño."""
    html_g = GR.grafico(g, "claro")
    if g.get("tipo") == "hemiciclo":
        return f'<div class="vgraf" style="animation-delay:.3s">{VS.hemiciclo_animado(html_g, 0.6, 1.6)}</div>'
    return f'<div class="vgraf{" vimg" if g.get("tipo") == "imagen" else ""}">{html_g}</div>'


def escena(d, i, lista=None):
    """Devuelve (html, duración) de la escena i del vídeo."""
    lista = lista or escenas(d)
    tipo, c, dur = lista[i][:3]
    total = len(lista)
    v = opciones(d)
    if tipo == "portada":
        p = d["portada"]
        # Lo primero que se ve está ya en pantalla en el primer fotograma: sin animación de entrada.
        busca = (f'<span class="busca"><svg viewBox="0 0 24 24">{IC["lupa"]}</svg>{e(v["busqueda"])}</span>' if v.get("busqueda")
                 else f'<span class="fecha">{e(d["fecha"])}</span>')
        con_img = (p.get("grafico") or {}).get("tipo") == "imagen"   # con imagen, el título más pequeño y sin subtítulo
        h1 = '<h1 class="h1img">' if con_img else "<h1>"
        cuerpo = (f'<div class="cuerpo">{busca}'
                  f'{h1}{e(v.get("gancho") or p["titular"])}</h1>'
                  + ("" if con_img else f'<p class="sub a" style="animation-delay:.9s">{e(v.get("sub") or p["sub"])}</p>') + '</div>'
                  + ("" if GR.es_fondo(p.get("grafico")) else grafico_portada(p["grafico"]) if p.get("grafico") else
                  '<svg class="arcos traza" viewBox="0 0 34 22"><path pathLength="1" style="animation-delay:.5s" d="M3 20a14 14 0 0 1 28 0" fill="none" stroke="#c8ebe6" stroke-width="3.6" stroke-linecap="round"/>'
                  '<path pathLength="1" style="animation-delay:.9s" d="M9 20a8 8 0 0 1 16 0" fill="none" stroke="#dddcf9" stroke-width="3.6" stroke-linecap="round"/></svg>'))
        clase = ""
        if GR.es_fondo(p.get("grafico")):
            cuerpo = GR.fondo(p["grafico"]) + cuerpo
            clase = "con-fondo"
    elif tipo == "clave":
        txt, lista_c, claro = textos_clave(c, v)
        # El texto aparece entero pero apagado y se va encendiendo palabra a palabra mientras habla la voz.
        n_txt, n_claro = palabras(txt), palabras(claro)
        ini, fin = 0.9, max(1.7, dur - 1.2)
        corte = ini + (fin - ini) * n_txt / max(1, n_txt + n_claro)
        t = 0.9
        html_txt = ""
        if txt:
            html_txt += f'<p class="txt a" style="animation-delay:.7s">{VS.palabras(txt, ini, corte)}</p>'
            t += 0.8
        if lista_c:
            html_txt += '<ul class="lista">' + "".join(f'<li class="a" style="animation-delay:{t+0.45*k:.2f}s">{e(x)}</li>' for k, x in enumerate(lista_c)) + "</ul>"
            t += 0.45 * len(lista_c) + 0.4
        if claro:
            html_txt += (f'<p class="claro a" style="animation-delay:{max(0.7, corte - 0.3):.2f}s"><b>{e(c.get("claro_t","Qué significa"))}</b>'
                         f'{VS.palabras(claro, corte, fin)}</p>')
        fuente = f'<p class="fuente a" style="animation-delay:{t:.2f}s">Fuente: {e(c["fuente"])}</p>' if c.get("fuente") else ""
        cuerpo = (f'<div class="cuerpo">'
                  f'<p class="etq a" style="animation-delay:.05s">{e(c["etq"])}</p>'
                  f'<h2 class="a" style="animation-delay:.2s">{e(c["titular"])}</h2>'
                  f'{html_txt}{fuente}</div>{VS.visual(c)}')
        clase = "con-vis"
    else:
        ci = d["cierre"]
        cuerpo = (f'<div class="cuerpo"><h2 class="a" style="animation-delay:.1s">{e(v.get("compartir") or ci["titular"])}</h2>'
                  f'<p class="web a" style="animation-delay:.5s">{e(ci["web"])}</p>'
                  f'<p class="aviso a" style="animation-delay:.9s">{e(d["fecha"])} · {e(ci["aviso"])}</p></div>')
        clase = "osc"
    color = "#ffffff" if clase == "osc" else "#17191f"
    page = (f'<!doctype html><html lang="es"><meta charset="utf-8"><style>{CSS.replace("FUENTE", FUENTE)}{GR.CSS}{VS.CSS}</style><body class="{clase}">'
            f'<section class="s {clase}"><div class="amb"><i></i><i></i></div>{barras(i, total, dur)}<div class="marca">{LOGO.format(c=color)}Monitor político</div>{cuerpo}</section></body></html>')
    return page, dur


async def render(entrada, salida, muestras=False, voz=None):
    """voz: None (vídeo sin sonido) o lo que devuelve locucion.prepara(): duraciones reales de cada escena y la pista de audio."""
    from playwright.async_api import async_playwright  # aquí, para poder validar sin tener playwright
    d = json.load(open(entrada))
    lista = escenas(d, voz=bool(voz))
    if voz:
        lista = [(t, c, f) for (t, c, _), f in zip(lista, voz["duraciones"])]
    n = len(lista)
    print(f"vídeo: {n} escenas, {round(sum(x[2] for x in lista), 1)} s, {'con' if voz else 'sin'} voz", flush=True)
    tmp = pathlib.Path(salida).with_suffix("")
    tmp.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)
        pg = await b.new_page(viewport={"width": W, "height": H})
        partes = []
        for i in range(n):
            page, dur = escena(d, i, lista)
            html_f = tmp / f"escena-{i+1:02d}.html"
            html_f.write_text(page)
            await pg.goto(html_f.resolve().as_uri())
            await pg.evaluate("document.fonts.ready")
            await pg.evaluate("document.getAnimations().forEach(a=>a.pause())")
            frames = int(round(dur * FPS))
            if muestras:
                await pg.evaluate(f"document.getAnimations().forEach(a=>a.currentTime={dur*1000-1})")
                await pg.screenshot(path=str(tmp / f"muestra-{i+1:02d}.jpg"), type="jpeg", quality=92)
                continue
            parte = tmp / f"escena-{i+1:02d}.mp4"
            temp = tmp / f"escena-{i+1:02d}.tmp.mp4"
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                                   "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                                   "-r", str(FPS), str(temp)], stdin=subprocess.PIPE)
            for f in range(frames):
                t = f / FPS * 1000
                await pg.evaluate(f"document.getAnimations().forEach(a=>a.currentTime={t})")
                ff.stdin.write(await pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                raise SystemExit(f"ffmpeg falló en la escena {i+1}")
            os.replace(temp, parte)
            partes.append(parte)
            print("escena", i + 1, "lista", flush=True)
        await b.close()
    if muestras:
        print("muestras en", tmp)
        return
    lista = tmp / "lista.txt"
    lista.write_text("".join(f"file '{x.resolve()}'\n" for x in partes))
    temp = pathlib.Path(salida).with_name(pathlib.Path(salida).stem + ".tmp.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy",
                    "-movflags", "+faststart", str(temp)], check=True)
    if voz:
        con = temp.with_name(temp.stem + ".voz.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(temp), "-i", str(voz["audio"]), "-map", "0:v:0", "-map", "1:a:0",
                        "-c", "copy", "-movflags", "+faststart", str(con)], check=True)
        os.replace(con, temp)
    os.replace(temp, salida)
    print("vídeo:", salida)


if __name__ == "__main__":
    asyncio.run(render(sys.argv[1], sys.argv[2], "--muestras" in sys.argv))
