"""Descarga cada mañana lo publicado en los boletines oficiales autonómicos.

Lee las fuentes de scripts/boletines.json y guarda:
  data/ccaa/AAAA-MM-DD.json  lo de ese día, comunidad por comunidad
  data/ccaa/ultimo.json      copia del más reciente
Cada comunidad lleva un "estado" (ok, vacio, error, sin_fuente) para ver de un
vistazo qué fuentes fallan. Un fallo en una comunidad no detiene las demás.

Tipos de fuente:
  rss     una fuente RSS o Atom
  xml     un XML propio (se buscan elementos con título); {AAAAMMDD} se cambia por la fecha
  json    una lista JSON de datos abiertos (se buscan claves de título, enlace y fecha)
  enlace  una página en la que se busca el enlace del sumario del día
          (campo "patron", expresión regular) y se lee ese XML
"""
import json
import re
import ssl
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin

RAIZ = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36 monitor-politico"
CTX_VIEJO = ssl.create_default_context()
CTX_VIEJO.set_ciphers("DEFAULT@SECLEVEL=1")
DISPOSICION = re.compile(r"^\s*(ley|decreto|decreto[- ]ley|decreto legislativo|orden|acuerdo|resoluci[oó]n|correcci[oó]n)\b", re.I)


def bajar(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*", "Accept-Language": "es-ES,es;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read(5_000_000)
    except urllib.error.URLError as e:
        if "SSL" not in str(e):
            raise
        with urllib.request.urlopen(req, timeout=timeout, context=CTX_VIEJO) as r:
            return r.read(5_000_000)


def arregla(t):
    """Limpia espacios y corrige textos UTF-8 leídos como Latin-1 (Ã©, Ã³...)."""
    t = re.sub(r"\s+", " ", (t or "")).strip()
    if "Ã" in t or "Â" in t:
        try:
            t = t.encode("latin-1").decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return t


def hijo(e, *nombres):
    for c in e:
        if c.tag.split("}")[-1].lower() in nombres:
            if c.tag.split("}")[-1].lower() == "link" and c.get("href"):
                return c.get("href")
            return c.text or ""
    return ""


def fecha_de(texto):
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        return parsedate_to_datetime(texto).date()
    except (TypeError, ValueError):
        pass
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", texto)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", texto)
    if m:
        return date(int(m[3]), int(m[2]), int(m[1]))
    return None


def leer_rss(datos, fuente):
    raiz = ET.fromstring(datos)
    out = []
    for e in raiz.iter():
        if e.tag.split("}")[-1] not in ("item", "entry"):
            continue
        f = fecha_de(hijo(e, "pubdate", "date", "updated", "published"))
        titulo = arregla(hijo(e, "title"))
        resumen = arregla(re.sub(r"<[^>]+>", " ", hijo(e, "description", "summary", "content")))
        # algunos boletines (BOCM) titulan “Orden Nº 1 / Boletín Nº 287”: el texto útil va en la descripción
        if resumen and (not titulo or re.match(fuente.get("titulo_generico", r"^$"), titulo)):
            titulo = resumen
        out.append({
            "titulo": titulo[:600],
            "url": arregla(hijo(e, "link", "guid")),
            "fecha": f.isoformat() if f else None,
            "seccion": fuente.get("seccion") or arregla(hijo(e, "category"))[:120] or None,
        })
    return out


def leer_xml_generico(datos, fuente, base):
    """Para sumarios XML sin formato RSS: recoge elementos con título y, si lo hay, enlace."""
    raiz = ET.fromstring(datos)
    out = []
    campos_t = {c.lower() for c in fuente.get("campos_titulo", ["titulo", "title", "sumario"])}
    for e in raiz.iter():
        titulo = enlace = seccion = fecha = ""
        for c in e:
            n = c.tag.split("}")[-1].lower()
            v = (c.text or "").strip()
            if not v:
                continue
            if n in campos_t and not titulo:
                titulo = v
            elif n in ("url", "urlpdf", "url_pdf", "enlace", "link", "href", "pdf", "html", "urlhtml") and not enlace:
                enlace = v
            elif n in ("seccion", "section", "apartado") and not seccion:
                seccion = v
            elif n in ("fecha", "date", "fechapublicacion") and not fecha:
                fecha = v
        if enlace and "<" in enlace:
            # el BOA mete etiquetas <enlace> escapadas dentro del texto: se toma la primera URL bien formada
            urls = re.findall(r"https?://[^<>\s\"']+", enlace)
            enlace = urls[0] if urls else ""
        if titulo:
            f = fecha_de(fecha) or (date(int(fecha[:4]), int(fecha[4:6]), int(fecha[6:8])) if re.match(r"^\d{8}$", fecha) else None)
            out.append({"titulo": arregla(titulo)[:600], "url": urljoin(base, enlace) if enlace else None,
                        "fecha": f.isoformat() if f else None, "seccion": arregla(seccion)[:120] or fuente.get("seccion")})
    return out


def leer_json(datos, fuente):
    """Listas JSON (por ejemplo, datos abiertos Socrata): busca las claves de título, enlace y fecha."""
    filas = json.loads(datos)
    if isinstance(filas, dict):
        filas = next((v for v in filas.values() if isinstance(v, list)), [])
    out = []
    for r in filas if isinstance(filas, list) else []:
        if not isinstance(r, dict):
            continue
        def busca(*pistas):
            for k, v in r.items():
                kk = k.lower()
                if any(p in kk for p in pistas):
                    return v.get("url") if isinstance(v, dict) else v
            return ""
        titulo = str(busca(*fuente.get("claves_titulo", ["t_tol", "titol", "titulo", "title"])) or "")
        if not titulo:
            continue
        f = fecha_de(str(busca(*fuente.get("claves_fecha", ["data_de_publicaci", "fecha", "date"])) or ""))
        out.append({"titulo": arregla(titulo)[:600], "url": str(busca(*fuente.get("claves_url", ["url", "enlla"])) or "") or None,
                    "fecha": f.isoformat() if f else None, "seccion": fuente.get("seccion")})
    return out


def leer_fuente(f):
    if f["tipo"] == "rss":
        return leer_rss(bajar(f["url"]), f)
    if f["tipo"] == "xml":
        return leer_xml_generico(bajar(f["url"].replace("{AAAAMMDD}", HOY.strftime("%Y%m%d"))), f, f["url"])
    if f["tipo"] == "json":
        return leer_json(bajar(f["url"]), f)
    if f["tipo"] == "enlace":
        pagina = bajar(f["pagina"]).decode("utf-8", "replace")
        m = re.search(f["patron"], pagina)
        if not m:
            raise ValueError("no se encontró el enlace del sumario en la página")
        url = urljoin(f["pagina"], m.group(0))
        datos = bajar(url)
        try:
            items = leer_rss(datos, f)
            if items:
                return items
        except ET.ParseError:
            pass
        return leer_xml_generico(datos, f, url)
    raise ValueError(f"tipo de fuente desconocido: {f['tipo']}")


HOY = datetime.now(timezone.utc).date()


def main():
    global HOY
    hoy = HOY = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1] else datetime.now(timezone.utc).date()
    cfg = json.loads((RAIZ / "scripts" / "boletines.json").read_text(encoding="utf-8"))
    desde = hoy - timedelta(days=cfg.get("dias_atras", 2))
    salida = {"fecha": hoy.isoformat(), "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ccaa": {}}
    for ccaa, info in cfg["comunidades"].items():
        r = {"boletin": info.get("boletin"), "portada": info.get("portada")}
        fuentes = info.get("fuentes", [])
        if not fuentes:
            r["estado"] = "sin_fuente"
            salida["ccaa"][ccaa] = r
            continue
        items, errores = [], []
        for f in fuentes:
            try:
                items += leer_fuente(f)
            except Exception as e:  # noqa: BLE001
                errores.append(f"{f.get('url') or f.get('pagina')}: {str(e)[:160]}")
        vistos, limpios = set(), []
        for it in items:
            clave = it.get("url") or it["titulo"]
            if not it["titulo"] or clave in vistos:
                continue
            if it.get("fecha") and it["fecha"] < desde.isoformat():
                continue
            vistos.add(clave)
            it["disposicion"] = bool(DISPOSICION.match(it["titulo"]))
            limpios.append(it)
        r["items"] = limpios
        if errores:
            r["errores"] = errores
        r["estado"] = "ok" if limpios else ("error" if errores and len(errores) == len(fuentes) else "vacio")
        salida["ccaa"][ccaa] = r
        print(f"{ccaa}: {r['estado']} ({len(limpios)})", file=sys.stderr)
    out = RAIZ / "data" / "ccaa"
    out.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(salida, ensure_ascii=False, indent=1)
    (out / f"{hoy.isoformat()}.json").write_text(texto, encoding="utf-8")
    (out / "ultimo.json").write_text(texto, encoding="utf-8")


if __name__ == "__main__":
    main()
