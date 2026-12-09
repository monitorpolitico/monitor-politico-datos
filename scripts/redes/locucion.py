"""Locución de los vídeos de redes con ElevenLabs.

La usa render.py antes de generar video.mp4. Configuración en scripts/redes/locucion.json (voz, modelo, idioma...).
La clave de la API sale de la variable de entorno ELEVENLABS_API_KEY (secreto del repositorio en GitHub).

Para cada pantalla del vídeo pide a ElevenLabs el audio de su texto (video.narracion del spec o, si no está,
lo que sale escrito en la pantalla), alarga o acorta la pantalla para que dure lo que su audio y monta la pista entera.

Deja en docs/redes/<carpeta>/:
  voz/escena-NN-<huella>.mp3   audio de cada pantalla; si el texto no cambia se reutiliza y no se gastan créditos
  voz/escena-NN-<huella>.json  cuándo empieza y acaba cada palabra en ese audio, para que el texto del vídeo se encienda
                               justo cuando la voz lo dice. ElevenLabs lo da junto con el audio (endpoint with-timestamps);
                               para un audio ya guardado sin tiempos se pide la alineación forzada (cuesta muy poco).
                               “sincronia”: false en locucion.json lo apaga. Sin tiempos, el texto se enciende a ritmo estimado.
“tempo” en locucion.json acelera la voz sin cambiar el tono (1.1 = un 10 % más rápida); se aplica al montar la pista.
  voz.json                     estado (ok, desactivada, sin_clave o error), textos, duraciones y caracteres gastados
Si algo falla, prepara() devuelve None y el vídeo sale sin voz, como antes.
"""
import base64, hashlib, json, math, os, pathlib, subprocess, time, urllib.error, urllib.request

import video

API = "https://api.elevenlabs.io/v1/text-to-speech/{voz}?output_format={formato}"
API_TIEMPOS = "https://api.elevenlabs.io/v1/text-to-speech/{voz}/with-timestamps?output_format={formato}"
API_ALINEA = "https://api.elevenlabs.io/v1/forced-alignment"
SR = 44100  # muestras por segundo de la pista: 1470 por fotograma a 30 fps, así audio y vídeo cuadran


def dur_audio(f):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def llama(url, cuerpos, clave, accept, multipart=None):
    """POST a ElevenLabs. cuerpos: lista de cuerpos JSON a probar en orden (si la API rechaza uno con 400/422, prueba el
    siguiente). Los errores de saturación (429, 5xx) se reintentan. Devuelve los bytes de la respuesta."""
    ultimo = "sin respuesta"
    for body in cuerpos:
        codigo = None
        for espera in (0, 5, 20):
            time.sleep(espera)
            datos, tipo = multipart if multipart else (json.dumps(body).encode(), "application/json")
            req = urllib.request.Request(url, data=datos, method="POST",
                                         headers={"xi-api-key": clave, "Content-Type": tipo, "Accept": accept})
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


def palabras_de(al):
    """Alineación por letras de ElevenLabs -> [{"p": palabra, "i": inicio, "f": fin}] (segundos del audio)."""
    if not al:
        return None
    out, actual = [], None
    for ch, a, b in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if ch.isspace():
            actual = None
            continue
        if actual is None:
            actual = {"p": "", "i": round(a, 3), "f": round(b, 3)}
            out.append(actual)
        actual["p"] += ch
        actual["f"] = round(b, 3)
    return out or None


def pide(texto, antes, despues, cfg, clave):
    """Devuelve (mp3, palabras) de un texto; palabras es None si ElevenLabs no da los tiempos. Primero con idioma y
    contexto (texto anterior y siguiente, para que la entonación enlace); si la API no acepta esos campos con este modelo,
    lo repite sin ellos. Si el endpoint con tiempos falla, pide solo el audio, como antes."""
    cuerpo = {"text": texto, "model_id": cfg["modelo"]}
    if cfg.get("ajustes"):
        cuerpo["voice_settings"] = cfg["ajustes"]
    extra = {k: v for k, v in (("language_code", cfg.get("idioma")), ("previous_text", antes), ("next_text", despues)) if v}
    cuerpos = [dict(cuerpo, **extra), cuerpo] if extra else [cuerpo]
    formato = cfg.get("formato", "mp3_44100_128")
    if cfg.get("sincronia", True):
        try:
            r = json.loads(llama(API_TIEMPOS.format(voz=cfg["voz"], formato=formato), cuerpos, clave, "application/json"))
            return base64.b64decode(r["audio_base64"]), palabras_de(r.get("alignment") or r.get("normalized_alignment"))
        except Exception as e:
            print("LOCUCIÓN: ElevenLabs no ha dado los tiempos de las palabras; se pide solo el audio:", str(e)[:200], flush=True)
    return llama(API.format(voz=cfg["voz"], formato=formato), cuerpos, clave, "audio/mpeg"), None


def alinea(mp3, texto, clave):
    """Tiempos de cada palabra de un audio ya hecho (alineación forzada de ElevenLabs)."""
    limite = "----monitorpolitico" + hashlib.md5(os.urandom(8)).hexdigest()
    datos = (f'--{limite}\r\nContent-Disposition: form-data; name="text"\r\n\r\n{texto}\r\n'
             f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="{mp3.name}"\r\n'
             f'Content-Type: audio/mpeg\r\n\r\n').encode() + mp3.read_bytes() + f'\r\n--{limite}--\r\n'.encode()
    r = json.loads(llama(API_ALINEA, [None], clave, "application/json",
                         multipart=(datos, f"multipart/form-data; boundary={limite}")))
    out = [{"p": w["text"].strip(), "i": round(w["start"], 3), "f": round(w["end"], 3)}
           for w in r.get("words", []) if w.get("text", "").strip()]
    return out or None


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
    """Genera la locución del vídeo de d. Devuelve {"duraciones": [...], "audio": ruta, "palabras": [...]} o None (vídeo
    sin voz). palabras: por pantalla, [{"p", "i", "f"}] con los tiempos en segundos de la pantalla, o None si no hay."""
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
        piezas, duraciones, palabras, gastados = [], [], [], 0
        for i, ((tipo, _c, _e), texto) in enumerate(zip(lista, textos)):
            huella = hashlib.sha256(json.dumps([cfg["voz"], cfg["modelo"], cfg.get("ajustes"), cfg.get("idioma"), texto],
                                               ensure_ascii=False).encode()).hexdigest()[:12]
            f = dvoz / f"escena-{i + 1:02d}-{huella}.mp3"
            fj = f.with_suffix(".json")
            if not f.exists():
                antes = textos[i - 1] if i else None
                despues = textos[i + 1] if i + 1 < len(textos) else None
                audio, pal = pide(texto, antes, despues, cfg, clave)
                f.write_bytes(audio)
                gastados += len(texto)
                if pal:
                    fj.write_text(json.dumps({"origen": "tts", "palabras": pal}, ensure_ascii=False) + "\n")
            if cfg.get("sincronia", True) and not fj.exists():
                try:
                    pal = alinea(f, texto, clave)
                    if pal:
                        fj.write_text(json.dumps({"origen": "alineacion", "palabras": pal}, ensure_ascii=False) + "\n")
                except Exception as e:
                    print(f"LOCUCIÓN: sin tiempos de las palabras en la pantalla {i + 1}:", str(e)[:200], flush=True)
            sinc = json.loads(fj.read_text()) if cfg.get("sincronia", True) and fj.exists() else None
            tempo = cfg.get("tempo", 1.0)
            pre = video.PRE[tipo]
            # tiempos en la pantalla: la voz empieza PRE s después y va acelerada por “tempo”
            palabras.append([{"p": w["p"], "i": round(pre + w["i"] / tempo, 3), "f": round(pre + w["f"] / tempo, 3)}
                             for w in sinc["palabras"]] if sinc else None)
            a = dur_audio(f) / tempo
            fotogramas = math.ceil(round(max(video.MIN_VOZ[tipo], video.PRE[tipo] + a + video.POST) * video.FPS, 6))
            duraciones.append(fotogramas / video.FPS)
            piezas.append({"tipo": tipo, "texto": texto, "archivo": f"voz/{f.name}", "audio_s": round(a, 2),
                           "pantalla_s": round(fotogramas / video.FPS, 2), "sincronia": sinc["origen"] if sinc else "no"})
        usados = {p["archivo"] for p in piezas}
        for viejo in list(dvoz.glob("*.mp3")) + list(dvoz.glob("*.json")):
            if f"voz/{viejo.with_suffix('.mp3').name}" not in usados:
                viejo.unlink()
        audio = pista(piezas, duraciones, carpeta, cfg)
        guarda(estado="ok", duracion_s=round(sum(duraciones), 1), caracteres=gastados, piezas=piezas)
        print(f"LOCUCIÓN: {len(piezas)} pantallas, {round(sum(duraciones), 1)} s, {gastados} caracteres gastados", flush=True)
        return {"duraciones": duraciones, "audio": audio, "palabras": palabras}
    except Exception as e:
        guarda(estado="error", mensaje=str(e)[:500])
        print("LOCUCIÓN: error, el vídeo sale sin voz:", e, flush=True)
        return None
