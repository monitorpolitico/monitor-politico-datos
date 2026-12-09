"""Genera las imágenes y el vídeo de redes de cada docs/redes/<carpeta>/spec.json que aún no los tenga.

Uso: python scripts/redes/render.py [carpeta ...]   (sin argumentos: todas las pendientes)
     python scripts/redes/render.py --validar carpeta   (solo comprueba el spec, sin generar nada)
Crea carrusel-01.png ... y video.mp4 junto a spec.json. Si la locución está activa (scripts/redes/locucion.json)
y hay clave de ElevenLabs, el vídeo lleva voz; el resultado de la locución queda en voz.json.
"""
import asyncio, json, pathlib, re, shutil, sys, unicodedata
AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import grafico as GR

RAIZ = AQUI.parent.parent / "docs" / "redes"
IC = json.load(open(AQUI / "iconos.json"))
LIM = {"titular_portada": 80, "titular": 60, "txt": 170, "claro": 130, "lista": 60,
       "busqueda": 40, "gancho": 80, "sub": 90, "compartir": 60, "tiktok_titulo": 90, "tiktok_texto": 300}
# Hashtags que no ayudan a encontrar el vídeo (demasiado genéricos): no se usan en TikTok.
GENERICOS = {"politica", "espana", "actualidad", "noticias"}


def plano(t):
    """Minúsculas y sin tildes, para comparar textos."""
    return "".join(ch for ch in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(ch) != "Mn")


def valida_video(d):
    """Bloque “video” y texto de TikTok: el vídeo corto de un solo tema y las reglas de búsqueda."""
    err = []
    v = d.get("video")
    if not isinstance(v, dict):
        return ["falta “video” (al menos con “busqueda”)"]
    b = v.get("busqueda", "")
    if not 3 <= len(b) <= LIM["busqueda"]:
        err.append(f"video.busqueda: entre 3 y {LIM['busqueda']} caracteres")
    for k in ("gancho", "sub", "compartir"):
        if len(v.get(k, "")) > LIM[k]:
            err.append(f"video.{k} demasiado largo ({len(v[k])} > {LIM[k]})")
    sel = v.get("claves", [1])
    n = len(d["claves"])
    if sel != "todas" and (not isinstance(sel, list) or not sel or len(set(sel)) != len(sel)
                           or not all(isinstance(i, int) and 1 <= i <= n for i in sel)):
        err.append(f"video.claves: “todas” o una lista de números entre 1 y {n} sin repetir")
    tt = d["tiktok"]
    if len(tt.get("titulo", "")) > LIM["tiktok_titulo"]:
        err.append(f"tiktok.titulo demasiado largo ({len(tt['titulo'])} > {LIM['tiktok_titulo']})")
    texto = tt.get("texto", "")
    if len(texto) > LIM["tiktok_texto"]:
        err.append(f"tiktok.texto demasiado largo ({len(texto)} > {LIM['tiktok_texto']})")
    if b and plano(b) not in plano(texto[:150]):
        err.append("tiktok.texto: la frase de video.busqueda tiene que estar al principio (en los primeros 150 caracteres)")
    if "hecho con ia" in plano(texto):
        err.append("tiktok.texto: sin “Hecho con IA” (TikTok ya pone su etiqueta de contenido con IA)")
    tope = 90 if v.get("narracion") else 60
    if "maximo" in v and not (isinstance(v["maximo"], (int, float)) and 15 <= v["maximo"] <= tope):
        err.append(f"video.maximo: un número de segundos entre 15 y {tope}")
    if "voz" in v and not isinstance(v["voz"], bool):
        err.append("video.voz: true o false")
    nar = v.get("narracion")
    if nar is not None:
        esperadas = (n if sel == "todas" else len(sel) if isinstance(sel, list) else 0) + 2
        if not isinstance(nar, list) or len(nar) != esperadas:
            err.append(f"video.narracion: una lista con {esperadas} textos (portada, cada clave del vídeo y cierre)")
        elif not all(isinstance(x, str) and 3 <= len(x) <= 400 for x in nar):
            err.append("video.narracion: cada texto entre 3 y 400 caracteres")
    tags = [plano(x) for x in re.findall(r"#(\w+)", texto)]
    malos = sorted({x for x in tags if x in GENERICOS})
    if malos:
        err.append("tiktok.texto: quita los hashtags genéricos " + ", ".join("#" + x for x in malos))
    if len(tags) > 4:
        err.append(f"tiktok.texto: como mucho 4 hashtags ({len(tags)})")
    return err


def avisos(d, nombre):
    """Duración del vídeo y cosas que no bloquean pero conviene mirar."""
    import video
    v = d.get("video") or {}
    dur = video.duracion(d)
    pedidas, salen = len(video.seleccion(d)), len(video.escenas(d)) - 2
    av = [f"vídeo de {dur} s con {salen} clave(s)" + (f" (estimado con la voz de {video.VOZ.get('nombre_voz', 'ElevenLabs')}; "
                                                       "la duración real la da el audio)" if video.con_voz(d) else "")]
    if salen < pedidas:
        av.append(f"aviso: el vídeo pasaba de {video.maximo(d):.0f} s; se quedan {salen} de las {pedidas} claves pedidas")
    elif dur > video.objetivo(d):
        av.append(f"aviso: mejor entre 15 y {video.objetivo(d):.0f} s; quita una clave o usa “breve”")
    texto = d["tiktok"].get("texto", "")
    n = len(re.findall(r"#\w+", texto))
    if n < 3:
        av.append(f"aviso: tiktok.texto, mejor 3 o 4 hashtags concretos del tema (hay {n})")
    if re.search(r"\badem[aá]s\b", texto, re.I):
        av.append("aviso: tiktok.texto, un solo tema por vídeo; lo demás del día, en la web")
    if v.get("busqueda") and plano(v["busqueda"]) not in plano(d["tiktok"].get("titulo", "")):
        av.append("aviso: conviene que tiktok.titulo lleve la frase de video.busqueda")
    return [f"{nombre}: {x}" for x in av]


def valida(d, nombre):
    err = []
    for k in ("fecha", "portada", "claves", "cierre", "instagram", "tiktok"):
        if k not in d:
            err.append(f"falta “{k}”")
    if err:
        return err
    if d.get("variante", "claro") not in ("claro", "color", "oscuro"):
        err.append("variante: claro, color u oscuro")
    if len(d["portada"].get("titular", "")) > LIM["titular_portada"]:
        err.append("portada.titular demasiado largo")
    err += GR.valida(d["portada"].get("grafico"))
    if not 3 <= len(d["claves"]) <= 6:
        err.append("entre 3 y 6 claves")
    for i, c in enumerate(d["claves"], 1):
        if c.get("icono") not in IC:
            err.append(f"clave {i}: icono no existe ({c.get('icono')})")
        if c.get("visual"):
            import visuales
            err += visuales.valida(c["visual"], i)
        for k in ("etq", "titular"):
            if not c.get(k):
                err.append(f"clave {i}: falta “{k}”")
        if not (c.get("txt") or c.get("lista")):
            err.append(f"clave {i}: falta txt o lista")
        for k in ("titular", "txt", "claro"):
            if len(c.get(k, "")) > LIM[k]:
                err.append(f"clave {i}: “{k}” demasiado largo ({len(c[k])} > {LIM[k]})")
        for x in c.get("lista", []):
            if len(x) > LIM["lista"]:
                err.append(f"clave {i}: elemento de lista demasiado largo")
    if "«" in json.dumps(d, ensure_ascii=False) or "»" in json.dumps(d, ensure_ascii=False):
        err.append("usa comillas “ ” en vez de « » en todos los textos")
    n = len(d["claves"]) + 2
    alt = d["instagram"].get("alt", [])
    if len(alt) != n:
        err.append(f"instagram.alt debe tener {n} textos, uno por imagen")
    if not d["instagram"].get("texto") or len(d["instagram"]["texto"]) > 2200:
        err.append("instagram.texto vacío o de más de 2.200 caracteres")
    if not d["tiktok"].get("titulo") or not d["tiktok"].get("texto"):
        err.append("tiktok: falta titulo o texto")
    else:
        err += valida_video(d)
    return [f"{nombre}: {e}" for e in err]


def pendientes(args):
    carpetas = [RAIZ / a for a in args] if args else sorted(p.parent for p in RAIZ.glob("*/spec.json"))
    return [c for c in carpetas if (c / "spec.json").exists() and (args or not (c / "video.mp4").exists())]


def main(args):
    if args and args[0] == "--validar":
        errores = []
        for a in args[1:]:
            d = json.load(open(RAIZ / a / "spec.json"))
            e = valida(d, a)
            errores += e
            if not e:
                print("\n".join(avisos(d, a)))
        print("\n".join(errores) if errores else "OK")
        sys.exit(1 if errores else 0)
    import carrusel, locucion, video
    errores = []
    for c in pendientes(args):
        d = json.load(open(c / "spec.json"))
        e = valida(d, c.name)
        if e:
            errores += e
            continue
        try:
            GR.prepara(d["portada"].get("grafico"), c)   # descarga la imagen si el gráfico es de tipo “imagen”
            asyncio.run(carrusel.render(str(c / "spec.json"), str(c), prefijo="carrusel"))
            (c / "carrusel.html").unlink(missing_ok=True)
            voz = locucion.prepara(d, c)   # nunca falla: si no hay voz, devuelve None y el vídeo sale sin sonido
            asyncio.run(video.render(str(c / "spec.json"), str(c / "video.mp4"), voz=voz))
            shutil.rmtree(c / "video", ignore_errors=True)
        except SystemExit as x:
            errores.append(f"{c.name}: {x}")
        print("listo:", c.name, flush=True)
    if errores:
        (RAIZ / "errores.txt").write_text("\n".join(errores) + "\n")
        print("ERRORES:\n" + "\n".join(errores))
        sys.exit(1)
    (RAIZ / "errores.txt").unlink(missing_ok=True)


if __name__ == "__main__":
    main(sys.argv[1:])
