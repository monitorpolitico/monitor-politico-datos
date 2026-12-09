"""Vídeos de motion graphics (1080x1920, 30 fps) con la voz de ElevenLabs y animaciones de GSAP atadas a la voz.

Uso: python scripts/redes/motion.py docs/redes/<carpeta>            -> motion.mp4 en la carpeta
     python scripts/redes/motion.py docs/redes/<carpeta> --muestras 2.5 7 13   -> JPG de esos segundos, sin vídeo

La carpeta tiene:
  motion.html   la composición: una página que crea window.__tl, una línea de tiempo de GSAP en pausa
  spec.json     con video.narracion (lo que dice la voz en cada pantalla)
  voz.json, voz/   la locución que genera la acción “Imágenes y vídeos de redes” (scripts/redes/locucion.py),
                   con los tiempos de cada palabra (voz/escena-NN-<huella>.json)

Antes de cargar motion.html se define window.DATOS:
  {total, escenas: [{inicio, dur, texto, palabras: [{p, i, f}]}]}   (segundos del vídeo; i/f, inicio y fin de cada palabra)
La composición coloca cada animación en el segundo en que la voz dice la palabra que toca.
El render coloca la línea de tiempo en cada fotograma (determinista: el mismo vídeo cada vez) y añade la pista de voz.
"""
import asyncio, json, os, pathlib, subprocess, sys

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import locucion, video

FPS, W, H = 30, 1080, 1920
CHROME = video.CHROME


def datos(carpeta):
    """Escenas con su inicio, duración y palabras en segundos del vídeo, a partir de voz.json."""
    vz = json.load(open(carpeta / "voz.json"))
    if vz.get("estado") != "ok":
        raise SystemExit(f"la locución no está lista: {vz.get('estado')} {vz.get('mensaje', '')}")
    cfg = video.VOZ
    tempo = cfg.get("tempo", 1.0)
    escenas, t = [], 0.0
    for p in vz["piezas"]:
        pre = video.PRE[p["tipo"]]
        fj = (carpeta / p["archivo"]).with_suffix(".json")
        pal = json.load(open(fj))["palabras"] if fj.exists() else []
        escenas.append({"tipo": p["tipo"], "inicio": round(t, 3), "dur": p["pantalla_s"], "texto": p["texto"],
                        "palabras": [{"p": w["p"], "i": round(t + pre + w["i"] / tempo, 3), "f": round(t + pre + w["f"] / tempo, 3)}
                                     for w in pal]})
        t += p["pantalla_s"]
    return {"total": round(t, 3), "escenas": escenas}, vz["piezas"]


def pagina(carpeta, d):
    """motion.html con DATOS, la fuente y GSAP ya puestos (marcadores {{DATOS}}, {{FUENTE}}, {{GSAP}})."""
    html = (carpeta / "motion.html").read_text()
    return (html.replace("{{DATOS}}", json.dumps(d, ensure_ascii=False))
                .replace("{{FUENTE}}", (AQUI / "fuentes" / "AtkinsonHyperlegibleNext.ttf").as_uri())
                .replace("{{GSAP}}", (AQUI / "vendor" / "gsap.min.js").as_uri()))


async def render(carpeta, muestras=None):
    from playwright.async_api import async_playwright
    carpeta = pathlib.Path(carpeta)
    d, piezas = datos(carpeta)
    tmp = carpeta / "_motion"
    tmp.mkdir(exist_ok=True)
    (tmp / "motion.html").write_text(pagina(carpeta, d))
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME)
        pg = await b.new_page(viewport={"width": W, "height": H})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await pg.goto((tmp / "motion.html").resolve().as_uri())
        await pg.evaluate("document.fonts.ready")
        await pg.evaluate("document.getAnimations().forEach(a=>a.pause());0")
        if errores:
            raise SystemExit("error en motion.html: " + errores[0])
        coloca = "document.getAnimations().forEach(a=>a.currentTime={ms});window.__tl.seek({s},false);0"
        if muestras:
            for s in muestras:
                await pg.evaluate(coloca.format(ms=s * 1000, s=s))
                await pg.screenshot(path=str(carpeta / f"muestra-{s:05.2f}.jpg"), type="jpeg", quality=88)
            await b.close()
            print("muestras en", carpeta)
            return
        partes = []
        for k, e in enumerate(d["escenas"]):
            n0, n1 = round(e["inicio"] * FPS), round((e["inicio"] + e["dur"]) * FPS)
            temp, parte = tmp / f"escena-{k + 1:02d}.tmp.mp4", tmp / f"escena-{k + 1:02d}.mp4"
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                                   "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                                   "-r", str(FPS), str(temp)], stdin=subprocess.PIPE)
            for f in range(n0, n1):
                s = f / FPS + 1e-4
                await pg.evaluate(coloca.format(ms=s * 1000, s=s))
                ff.stdin.write(await pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() != 0:
                raise SystemExit(f"ffmpeg falló en la escena {k + 1}")
            os.replace(temp, parte)
            partes.append(parte)
            print(f"escena {k + 1}/{len(d['escenas'])} lista", flush=True)
        await b.close()
    lista = tmp / "lista.txt"
    lista.write_text("".join(f"file '{x.resolve()}'\n" for x in partes))
    mudo = tmp / "mudo.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(mudo)], check=True)
    audio = locucion.pista([{"tipo": p["tipo"], "archivo": p["archivo"]} for p in piezas], [e["dur"] for e in d["escenas"]],
                           carpeta, video.VOZ)
    temp = carpeta / "motion.tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mudo), "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
                    "-c", "copy", "-movflags", "+faststart", str(temp)], check=True)
    os.replace(temp, carpeta / "motion.mp4")
    print("vídeo:", carpeta / "motion.mp4", f"({d['total']} s)")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--muestras" in args:
        i = args.index("--muestras")
        asyncio.run(render(args[0], [float(x) for x in args[i + 1:]]))
    else:
        asyncio.run(render(args[0]))
