"""Locución de los vídeos de redes con ElevenLabs.

La usa render.py antes de generar video.mp4. Configuración en scripts/redes/locucion.json (voz, modelo, idioma...).
La clave de la API sale de la variable de entorno ELEVENLABS_API_KEY (secreto del repositorio en GitHub).

Para cada pantalla del vídeo pide a ElevenLabs el audio de su texto (video.narracion del spec o, si no está,
lo que sale escrito en la pantalla), alarga o acorta la pantalla para que dure lo que su audio y monta la pista entera.

Deja en docs/redes/<carpeta>/:
  voz/escena-NN-<huella>.mp3   audio de cada pantalla; si el texto no cambia se reutiliza y no se gastan créditos
«tempo» en locucion.json acelera la voz sin cambiar el tono (1.1 = un 10 % más rápida); se aplica al montar la pista.
  voz.json                     estado (ok, desactivada, sin_clave o error), textos, duraciones y caracteres gastados
Si algo falla, prepara() devuelve None y el vídeo sale sin voz, como antes.
"""
import hashlib, json, math, os, pathlib, subprocess, time, urllib.error, urllib.request

import video

API = "https://api.elevenlabs.io/v1/text-to-speech/{voz}?output_format={formato}"
SR = 44100  # muestras por segundo de la pista: 1470 por fotograma a 30 fps, así audio y vídeo cuadran


def dur_audio(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def pide(texto, antes, despues, cfg, clave):
    """Devuelve el mp3 de un texto. Primero con idioma y contexto (texto anterior y siguiente, para que la entonación
    enlace); si la API no acepta esos campos con este modelo, lo repite sin ellos. Los errores de saturación se reintentan."""
    cuerpo = {"text": texto, "model_id": cfg["modelo"]}
    if cfg.get("ajustes"):
        cuerpo["voice_settings"] = cfg["ajustes"]
    extra = {k: v for k, v in (("language_code", cfg.get("idioma")), ("previous_text", antes), ("next_text", despues)) if v}
    url = API.format(voz=cfg["voz"], formato=cfg.get("formato", "mp3_44100_128"))
    ultimo = "sin respuesta"
    for body in ([dict(cuerpo, **extra), cuerpo] if extra else [cuerpo]):
        codigo = None
        for espera in (0, 5, 20):
            time.sleep(espera)
            req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                         headers={"xi-api-key": clave, "Content-Type": "application/json", "Accept": "audio/mpeg"})
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    return r.read()
            except urllib.error.HTTPError as e:
                codigo = e.code
                ultimo = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}"
                if e.code != 429 and e.code < 500:
                    break
            except urllib.error.URLError as e:
                codigo, ultimo = None, f"sin conexión con ElevenLabs: {e.reason}"
        if codigo not in (400, 422):
            break
    raise RuntimeError(ultimo)


def pista(piezas, duraciones, carpeta, cfg):
    """Une los audios en una pista del largo exacto del vídeo: cada uno empieza PRE segundos después de su pantalla."""
    tmp = carpeta / "video"
    tmp.mkdir(exist_ok=True)
    trozos = []
    for i, (p, dur) in enumerate(zip(piezas, duraciones)):
        t = tmp / f"voz-{i + 1:02d}.wav"
        retraso = int(round(video.PRE[p["tipo"]] * 1000))
        tempo = cfg.get("tempo", 1.0)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(carpeta / p["archivo"]), "-af",
                        (f"atempo={tempo}," if tempo != 1 else "") +
                        f"aresample={SR},aformat=sample_fmts=s16:channel_layouts=mono,adelay={retraso}:all=1,"
                        f"apad,atrim=end_sample={round(dur * SR)}", "-c:a", "pcm_s16le", str(t)], check=True)
        trozos.append(t)
    lista = tmp / "voz-lista.txt"
    lista.write_text("".join(f"file '{x.resolve()}'\n" for x in trozos))
    salida = tmp / "voz.m4a"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-af",
                    f"loudnorm=I={cfg.get('volumen_lufs', -14)}:TP=-1.5:LRA=11,aresample={SR}",
                    "-ac", "2", "-c:a", "aac", "-b:a", "160k", str(salida)], check=True)
    return salida


def prepara(d, carpeta):
    """Genera la locución del vídeo de d. Devuelve {"duraciones": [...], "audio": ruta} o None (vídeo sin voz)."""
    carpeta = pathlib.Path(carpeta)
    cfg = video.VOZ
    estado = {"voz": cfg.get("nombre_voz") or cfg.get("voz"), "modelo": cfg.get("modelo")}

    def guarda(**k):
        estado.update(k)
        (carpeta / "voz.json").write_text(json.dumps(estado, ensure_ascii=False, indent=1) + "\n")

    if not video.con_voz(d):
        guarda(estado="desactivada")
        return None
    clave = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not clave:
        guarda(estado="sin_clave", mensaje="Falta el secreto ELEVENLABS_API_KEY en GitHub: el vídeo sale sin voz.")
        print("LOCUCIÓN: falta ELEVENLABS_API_KEY, el vídeo sale sin voz", flush=True)
        return None
    try:
        lista = video.escenas(d, voz=True)
        textos = video.narracion(d, lista)
        dvoz = carpeta / "voz"
        dvoz.mkdir(exist_ok=True)
        piezas, duraciones, gastados = [], [], 0
        for i, ((tipo, _c, _e), texto) in enumerate(zip(lista, textos)):
            huella = hashlib.sha256(json.dumps([cfg["voz"], cfg["modelo"], cfg.get("ajustes"), cfg.get("idioma"), texto],
                                               ensure_ascii=False).encode()).hexdigest()[:12]
            f = dvoz / f"escena-{i + 1:02d}-{huella}.mp3"
            if not f.exists():
                antes = textos[i - 1] if i else None
                despues = textos[i + 1] if i + 1 < len(textos) else None
                f.write_bytes(pide(texto, antes, despues, cfg, clave))
                gastados += len(texto)
            a = dur_audio(f) / cfg.get("tempo", 1.0)
            fotogramas = math.ceil(round(max(video.MIN_VOZ[tipo], video.PRE[tipo] + a + video.POST) * video.FPS, 6))
            duraciones.append(fotogramas / video.FPS)
            piezas.append({"tipo": tipo, "texto": texto, "archivo": f"voz/{f.name}", "audio_s": round(a, 2),
                           "pantalla_s": round(fotogramas / video.FPS, 2)})
        usados = {p["archivo"] for p in piezas}
        for viejo in dvoz.glob("*.mp3"):
            if f"voz/{viejo.name}" not in usados:
                viejo.unlink()
        audio = pista(piezas, duraciones, carpeta, cfg)
        guarda(estado="ok", duracion_s=round(sum(duraciones), 1), caracteres=gastados, piezas=piezas)
        print(f"LOCUCIÓN: {len(piezas)} pantallas, {round(sum(duraciones), 1)} s, {gastados} caracteres gastados", flush=True)
        return {"duraciones": duraciones, "audio": audio}
    except Exception as e:
        guarda(estado="error", mensaje=str(e)[:500])
        print("LOCUCIÓN: error, el vídeo sale sin voz:", e, flush=True)
        return None
