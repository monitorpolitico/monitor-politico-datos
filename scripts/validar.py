"""Comprueba y ordena los datos de la web (docs/datos/*.json).

Uso: python scripts/validar.py
Sale con código 1 si encuentra errores; los avisos no bloquean.
Si todo está bien, reescribe los archivos con un formato estable
(una entrada por línea) para que los cambios se lean bien en git.
"""
import json
import re
import sys
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / "docs" / "datos"
FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SECCIONES = ["Gobierno de España", "Congreso y Senado", "Comunidades autónomas",
             "Presupuestos", "Lo que no hemos podido comprobar"]
ESTADOS = {"aprobado", "proyecto", "elaboracion", "prorroga", "rechazado", "sincomprobar"}
TERRITORIOS = ["estado", "andalucia", "aragon", "asturias", "baleares", "canarias",
               "cantabria", "castillalamancha", "castillayleon", "cataluna", "valenciana",
               "extremadura", "galicia", "madrid", "murcia", "navarra", "paisvasco", "larioja",
               "ceuta", "melilla"]
GRUPOS = {"Instituciones", "Normas", "Dinero público", "Elecciones y gobierno", "Economía y mundo"}
TEMAS = {"vivienda", "trabajo", "impuestos", "pensiones", "salud", "educacion", "cultura", "igualdad",
         "medioambiente", "energia", "transporte", "justicia", "dinero", "instituciones", "migracion"}
CCAA = set(TERRITORIOS) - {"estado"}

errores, avisos = [], []


def err(m):
    errores.append(m)


def aviso(m):
    avisos.append(m)


def texto(v, donde):
    if not isinstance(v, str) or not v.strip():
        err(f"{donde}: falta el texto")
        return
    if "<" in v or ">" in v:
        err(f"{donde}: no uses < ni > en los textos")


def comillas(v, donde):
    """En toda la web se usan comillas “ ”, nunca « » (también al copiar títulos oficiales)."""
    if isinstance(v, str):
        if "«" in v or "»" in v:
            err(f"{donde}: usa comillas “ ” en vez de « »")
    elif isinstance(v, dict):
        for k, x in v.items():
            comillas(x, f"{donde}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            comillas(x, f"{donde}[{i}]")


def url_ok(u, donde, vacia=False):
    if vacia and u == "":
        return
    if not isinstance(u, str) or not u.startswith("https://"):
        err(f"{donde}: la url debe empezar por https://")


def cargar(nombre):
    p = DATOS / f"{nombre}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        err(f"{p.name}: no es JSON válido ({e})")
        return None


def validar_barridos(bs):
    vistas = set()
    for i, b in enumerate(bs):
        f = b.get("fecha", "")
        d = f"barridos[{f or i}]"
        if not FECHA.match(f):
            err(f"{d}: fecha con formato AAAA-MM-DD")
        if f in vistas:
            err(f"{d}: fecha repetida")
        vistas.add(f)
        texto(b.get("titular"), f"{d}.titular")
        res = b.get("resumen")
        if not res:
            aviso(f"{d}: falta el resumen “En pocas palabras”")
        else:
            for j, r in enumerate(res):
                texto(r, f"{d}.resumen[{j}]")
        for s in b.get("secciones", []):
            if s.get("t") not in SECCIONES:
                aviso(f"{d}: sección no prevista “{s.get('t')}”")
            for j, it in enumerate(s.get("items", [])):
                w = f"{d}.{s.get('t')}[{j}]"
                texto(it.get("txt"), w + ".txt")
                if "claro" in it:
                    texto(it.get("claro"), w + ".claro")
                else:
                    aviso(f"{w}: falta “Qué significa” (claro)")
                texto(it.get("src"), w + ".src")
                url_ok(it.get("url"), w)
                etiquetas(it, w)
        sem = b.get("semana")
        if sem is not None:
            if not isinstance(sem, dict) or not sem.get("puntos"):
                err(f"{d}.semana: necesita una lista de puntos")
            else:
                for j, pt in enumerate(sem["puntos"]):
                    texto(pt, f"{d}.semana.puntos[{j}]")
                if sem.get("titular") is not None:
                    texto(sem.get("titular"), f"{d}.semana.titular")
                for k in ("desde", "hasta"):
                    if k in sem and not FECHA.match(sem[k]):
                        err(f"{d}.semana.{k}: formato AAAA-MM-DD")
    bs.sort(key=lambda b: b.get("fecha", ""), reverse=True)


def etiquetas(it, w):
    temas = it.get("temas")
    if not temas:
        aviso(f"{w}: sin temas")
    elif not isinstance(temas, list) or any(t not in TEMAS for t in temas):
        err(f"{w}: temas deben ser de {sorted(TEMAS)}")
    cc = it.get("ccaa", [])
    if not isinstance(cc, list) or any(c not in CCAA for c in cc):
        err(f"{w}: ccaa deben ser ids de {sorted(CCAA)}")
    if "tipo" in it and it["tipo"] not in ("oficial", "prensa"):
        err(f"{w}: tipo debe ser oficial o prensa")


def validar_pendientes(ps):
    vistos = set()
    for i, x in enumerate(ps):
        d = f"pendientes[{x.get('id') or i}]"
        if not x.get("id") or x["id"] in vistos:
            err(f"{d}: id vacío o repetido")
        vistos.add(x.get("id"))
        texto(x.get("t"), d + ".t")
        if x.get("tipo") == "proceso":
            pasos = x.get("pasos")
            if not pasos:
                err(f"{d}: un proceso necesita pasos")
            for j, s in enumerate(pasos or []):
                texto(s.get("t"), f"{d}.pasos[{j}].t")
                if "d" in s and not FECHA.match(s["d"]):
                    err(f"{d}.pasos[{j}].d: formato AAAA-MM-DD")
                if "d" not in s and not s.get("aprox"):
                    err(f"{d}.pasos[{j}]: necesita d (fecha) o aprox (texto)")
        else:
            for k in ("desde", "limite", "prevista"):
                if k in x and not FECHA.match(x[k]):
                    err(f"{d}.{k}: formato AAAA-MM-DD")
        if "url" in x:
            url_ok(x["url"], d)
        cc = x.get("ccaa", [])
        if any(c not in CCAA for c in cc):
            err(f"{d}: ccaa no válida")


def validar_congreso(c):
    comp = c.get("composicion")
    if not comp:
        err("congreso: falta composicion")
        return
    total = comp.get("total", 350)
    gs = comp.get("grupos", [])
    ids = [g.get("id") for g in gs]
    if len(ids) != len(set(ids)):
        err("congreso: ids de grupo repetidos")
    if sum(int(g.get("escanos", 0)) for g in gs) != total:
        err(f"congreso: los escaños no suman {total}")
    for g in gs:
        if not re.match(r"^#[0-9a-fA-F]{6}$", g.get("color", "")):
            err(f"congreso[{g.get('id')}]: color #rrggbb")
    for i, v in enumerate(c.get("votaciones", [])):
        d = f"votaciones[{v.get('fecha', i)}]"
        if not FECHA.match(v.get("fecha", "")):
            err(f"{d}: fecha AAAA-MM-DD")
        texto(v.get("t"), d + ".t")
        if v.get("resultado") not in ("aprobado", "rechazado"):
            err(f"{d}: resultado aprobado o rechazado")
        url_ok(v.get("url"), d)
        suma = 0
        for g in v.get("grupos", []):
            for k in ("si", "no", "ab", "nv"):
                if not isinstance(g.get(k, 0), int) or g.get(k, 0) < 0:
                    err(f"{d}.{g.get('g')}.{k}: número entero")
            suma += sum(g.get(k, 0) for k in ("si", "no", "ab", "nv"))
            if g.get("g") not in ids:
                aviso(f"{d}: grupo {g.get('g')} no está en la composición")
        if suma > total:
            err(f"{d}: más votos ({suma}) que escaños ({total})")


def validar_presupuestos(ps):
    ids = [p.get("id") for p in ps]
    if sorted(ids) != sorted(TERRITORIOS):
        err(f"presupuestos: los ids deben ser exactamente {TERRITORIOS}")
    for p in ps:
        d = f"presupuestos[{p.get('id')}]"
        if p.get("estado") not in ESTADOS:
            err(f"{d}: estado no válido")
        texto(p.get("nombre"), d + ".nombre")
        texto(p.get("txt"), d + ".txt")
        url_ok(p.get("url", ""), d, vacia=True)
        if not FECHA.match(p.get("act", "")):
            err(f"{d}: act con formato AAAA-MM-DD")
    orden = {k: i for i, k in enumerate(TERRITORIOS)}
    ps.sort(key=lambda p: orden.get(p.get("id"), 99))


def validar_fechas(fs):
    for i, f in enumerate(fs):
        d = f"fechas[{f.get('d') or i}]"
        if not FECHA.match(f.get("d", "")):
            err(f"{d}: d con formato AAAA-MM-DD")
        if "h" in f and not FECHA.match(f["h"]):
            err(f"{d}: h con formato AAAA-MM-DD")
        texto(f.get("t"), d + ".t")
        texto(f.get("txt"), d + ".txt")
    fs.sort(key=lambda f: f.get("d", ""))


def validar_glosario(gs):
    vistos = set()
    for g in gs:
        d = f"glosario[{g.get('id')}]"
        if not g.get("id") or g["id"] in vistos:
            err(f"{d}: id vacío o repetido")
        vistos.add(g.get("id"))
        texto(g.get("t"), d + ".t")
        texto(g.get("def"), d + ".def")
        if not isinstance(g.get("alias", []), list):
            err(f"{d}: alias debe ser una lista")
        if g.get("g") not in GRUPOS:
            aviso(f"{d}: grupo no previsto “{g.get('g')}”")


FORMULAS = {"mayoria", "coalicion", "minoria"}
TIPOS_PROV = {"diputacion", "foral", "cabildo", "consell", "comunidad"}
VEREDICTOS = {"falso", "enganoso", "sinpruebas", "manipulado", "ia"}


def validar_gobiernos(g):
    par = g.get("partidos", {})
    for k, v in par.items():
        if not re.match(r"^#[0-9a-fA-F]{6}$", v.get("c", "")):
            err(f"gobiernos.partidos[{k}]: color #rrggbb")
        texto(v.get("n"), f"gobiernos.partidos[{k}].n")
    ids = [c.get("id") for c in g.get("ccaa", [])]
    if sorted(ids) != sorted(CCAA):
        err("gobiernos: deben estar las 17 comunidades más Ceuta y Melilla, una vez cada una")
    for c in g.get("ccaa", []):
        d = f"gobiernos[{c.get('id')}]"
        texto(c.get("presidencia"), d + ".presidencia")
        if c.get("partido") not in par:
            err(f"{d}: partido “{c.get('partido')}” no está en partidos")
        if c.get("formula") not in FORMULAS:
            err(f"{d}: formula debe ser {sorted(FORMULAS)}")
        socios = c.get("socios", [])
        if c.get("formula") == "coalicion" and not socios:
            err(f"{d}: una coalición necesita socios")
        if c.get("formula") != "coalicion" and socios:
            err(f"{d}: solo las coaliciones tienen socios")
        esc = c.get("escanos", [])
        en = [e[0] for e in esc]
        for e in esc:
            if e[0] not in par or not isinstance(e[1], int) or e[1] < 0:
                err(f"{d}.escanos: {e} no válido")
        for s in [c.get("partido")] + socios:
            if s not in en:
                err(f"{d}: {s} gobierna pero no tiene escaños anotados")
        total = sum(e[1] for e in esc)
        if c.get("total") != total:
            err(f"{d}: total ({c.get('total')}) no coincide con la suma de escaños ({total})")
        gob = sum(e[1] for e in esc if e[0] in [c.get("partido")] + socios)
        may = total // 2 + 1
        if c.get("formula") == "mayoria" and gob < may:
            err(f"{d}: dice mayoría absoluta pero tiene {gob} de {may} necesarios")
        if c.get("formula") == "minoria" and gob >= may:
            aviso(f"{d}: dice minoría pero suma mayoría ({gob} de {total})")
        if not FECHA.match(c.get("elecciones", "")):
            err(f"{d}: elecciones con formato AAAA-MM-DD")
        texto(c.get("proximas"), d + ".proximas")
        if not isinstance(c.get("poblacion"), int):
            err(f"{d}: poblacion debe ser un número entero")
    vistos = set()
    for p in g.get("provincias", []):
        d = f"gobiernos.provincias[{p.get('id')}]"
        if p.get("id") in vistos:
            err(f"{d}: id repetido")
        vistos.add(p.get("id"))
        if p.get("tipo") not in TIPOS_PROV:
            err(f"{d}: tipo debe ser {sorted(TIPOS_PROV)}")
        if p.get("partido") not in par:
            err(f"{d}: partido no está en partidos")
        if p.get("ccaa") not in ids:
            err(f"{d}: ccaa no válida")
        if not isinstance(p.get("poblacion"), int):
            err(f"{d}: poblacion debe ser un número entero")
    if not FECHA.match(g.get("actualizado", "")):
        err("gobiernos.actualizado: formato AAAA-MM-DD")


def validar_bulos(b):
    if not FECHA.match(b.get("actualizado", "")):
        err("bulos.actualizado: formato AAAA-MM-DD")
    texto(b.get("criterio"), "bulos.criterio")
    vistos = set()
    sem = b.get("semana", {})
    for lista, nombre in ((sem.get("items", []), "semana"), (b.get("vuelven", []), "vuelven")):
        for x in lista:
            d = f"bulos.{nombre}[{x.get('id')}]"
            if not x.get("id") or x["id"] in vistos:
                err(f"{d}: id vacío o repetido")
            vistos.add(x.get("id"))
            if nombre == "semana" and not FECHA.match(x.get("fecha", "")):
                err(f"{d}: fecha AAAA-MM-DD")
            if x.get("veredicto") not in VEREDICTOS:
                err(f"{d}: veredicto debe ser {sorted(VEREDICTOS)}")
            for k in ("circula", "explica", "pista", "verificador"):
                texto(x.get(k), f"{d}.{k}")
            url_ok(x.get("url"), d)
            if "datos" in x:
                texto(x["datos"], d + ".datos")
            if "fdatos" in x:
                texto(x["fdatos"].get("t"), d + ".fdatos.t")
                url_ok(x["fdatos"].get("url"), d + ".fdatos")
            if x.get("verificador") not in ("Maldita.es", "Newtral", "EFE Verifica", "Verificat"):
                err(f"{d}: solo verificadores IFCN: Maldita.es, Newtral, EFE Verifica o Verificat")
    for j, gx in enumerate(b.get("guia", [])):
        texto(gx.get("t"), f"bulos.guia[{j}].t")
        texto(gx.get("txt"), f"bulos.guia[{j}].txt")


ESTADOS_B = {"cumplida", "a-medias", "no"}
TEMAS_B = {"vivienda", "trabajo", "impuestos", "proteccion", "sanidad", "educacion", "inmigracion",
           "instituciones", "territorio", "transporte", "igualdad", "energia"}
ESTADOS_P = {"programa", "acuerdo", "en-marcha", "aprobada", "descartada"}


def validar_balance(b):
    if not FECHA.match(b.get("actualizado", "")):
        err("balance.actualizado: formato AAAA-MM-DD")
    an = b.get("anterior", {})
    for k in ("titulo", "gobierno", "fin", "metodo"):
        texto(an.get(k), f"balance.anterior.{k}")
    vistos = set()
    for m in an.get("medidas", []):
        d = f"balance.anterior[{m.get('id')}]"
        if not m.get("id") or m["id"] in vistos:
            err(f"{d}: id vacío o repetido")
        vistos.add(m.get("id"))
        if m.get("estado") not in ESTADOS_B:
            err(f"{d}: estado debe ser {sorted(ESTADOS_B)}")
        if m.get("tema") not in TEMAS_B:
            err(f"{d}: tema debe ser {sorted(TEMAS_B)}")
        for k in ("medida", "origen", "que"):
            texto(m.get(k), f"{d}.{k}")
        f = m.get("fuente") or {}
        texto(f.get("t"), d + ".fuente.t")
        url_ok(f.get("url"), d + ".fuente")
    for x in an.get("miradas", []):
        texto(x.get("txt"), "balance.anterior.miradas")
        url_ok(x.get("url"), "balance.anterior.miradas")
    ac = b.get("actual", {})
    for k in ("titulo", "estado", "nota"):
        texto(ac.get(k), f"balance.actual.{k}")
    par = b.get("partidos", {})
    for pg in ac.get("programas", []):
        if pg.get("partido") not in par:
            err(f"balance.actual.programas: partido {pg.get('partido')} no está en partidos")
        url_ok(pg.get("url"), "balance.actual.programas")
    for t in ac.get("temas", []):
        d = f"balance.actual[{t.get('tema')}]"
        if t.get("tema") not in TEMAS_B:
            err(f"{d}: tema debe ser {sorted(TEMAS_B)}")
        for k in par:
            for x in t.get(k, []):
                texto(x.get("txt"), f"{d}.{k}")
                if x.get("estado", "programa") not in ESTADOS_P:
                    err(f"{d}.{k}: estado debe ser {sorted(ESTADOS_P)}")
                if "url" in x:
                    url_ok(x["url"], f"{d}.{k}")


TEMAS_I = {"energia", "seguridad", "ue", "comercio", "migracion", "otros"}
TENDENCIAS = {"sube", "baja", "igual"}


def validar_internacional(d):
    if d is None:
        return
    if not FECHA.match(d.get("actualizado", "")):
        err("internacional: “actualizado” con fecha AAAA-MM-DD")
    for x in d.get("indicadores", []):
        n = f"internacional.indicadores[{x.get('id')}]"
        for k in ("id", "n", "valor", "u", "fecha"):
            if not x.get(k):
                err(f"{n}: falta “{k}”")
        if x.get("fecha") and not FECHA.match(x["fecha"]):
            err(f"{n}: fecha AAAA-MM-DD")
        if x.get("tend", "igual") not in TENDENCIAS:
            err(f"{n}: tend debe ser sube, baja o igual")
        if not (x.get("fuente") or {}).get("url", "").startswith("http"):
            err(f"{n}: falta la fuente con url")
    ids = set()
    for x in d.get("noticias", []):
        n = f"internacional.noticias[{x.get('id')}]"
        if x.get("id") in ids:
            err(f"{n}: id repetido")
        ids.add(x.get("id"))
        for k in ("id", "fecha", "tema", "titular", "txt", "claro", "src", "url"):
            if not x.get(k):
                err(f"{n}: falta “{k}”")
        if x.get("fecha") and not FECHA.match(x["fecha"]):
            err(f"{n}: fecha AAAA-MM-DD")
        if x.get("tema") not in TEMAS_I:
            err(f"{n}: tema no previsto “{x.get('tema')}”")
        if x.get("tipo") not in ("oficial", "prensa"):
            err(f"{n}: tipo oficial o prensa")
        if x.get("url") and not x["url"].startswith("http"):
            err(f"{n}: url no válida")
    for x in d.get("cadenas", []):
        if not x.get("titulo") or len(x.get("pasos", [])) < 2:
            err(f"internacional.cadenas[{x.get('id')}]: título y al menos dos pasos")
    for x in d.get("vigilar", []):
        if not x.get("txt") or (x.get("fecha") and not FECHA.match(x["fecha"])):
            err("internacional.vigilar: texto y fecha AAAA-MM-DD (o vacía)")


def validar_votaciones_xv(d):
    """Archivo generado (votaciones de la XV legislatura): solo se comprueba, no se reescribe."""
    if d is None:
        return
    ps = d.get("partidos", [])
    ids = [x.get("id") for x in ps]
    if len(ids) != len(set(ids)):
        err("votaciones-xv: ids de partido repetidos")
    nt, ntp = len(d.get("textos", [])), len(d.get("tipos", []))
    vistos = set()
    for v in d.get("votos", []):
        if len(v) not in (8, 9):
            err(f"votaciones-xv: votación mal formada {v[:2]}")
            continue
        i, f, tp, t, det, r, tot, partes = v[:8]
        dn = f"votaciones-xv[{i}]"
        if i in vistos:
            err(f"{dn}: id repetido")
        vistos.add(i)
        if not FECHA.match(f):
            err(f"{dn}: fecha AAAA-MM-DD")
        if not (0 <= tp < ntp) or not (0 <= t < nt) or not (-1 <= det < nt):
            err(f"{dn}: índice de tipo o texto fuera de rango")
        if r not in ("a", "r", "e"):
            err(f"{dn}: resultado a, r o e")
        if len(tot) != 4 or sum(tot) > 350:
            err(f"{dn}: totales")
        if partes is not None:
            if len(partes) != len(ps):
                err(f"{dn}: un dato por partido")
            elif [sum(x[k] for x in partes if x) for k in range(3)] != tot[:3]:
                aviso(f"{dn}: los votos por partido no suman los totales")


def validar_economia(d):
    """Archivo generado por scripts/economia.py: solo se comprueba, no se reescribe."""
    series = d.get("series") or {}
    if not series:
        err("economia: no hay series")
    if not FECHA.match(d.get("actualizado", "")):
        err("economia.actualizado: fecha AAAA-MM-DD")
    for k, s in series.items():
        dn = f"economia[{k}]"
        texto(s.get("t"), dn + ".t")
        if s.get("per") not in ("A", "T"):
            err(f"{dn}.per: A o T")
        for f in ("fuente", "fuente2"):
            if f in s:
                texto(s[f].get("t"), f"{dn}.{f}.t")
                url_ok(s[f].get("url"), f"{dn}.{f}.url")
        if "fuente" not in s:
            err(f"{dn}: falta la fuente")
        for n, pts in (s.get("s") or {}).items():
            if not pts:
                err(f"{dn}.{n}: serie vacía")
                continue
            claves = []
            for p in pts:
                if len(p) != 2 or not isinstance(p[1], (int, float)) or isinstance(p[1], bool):
                    err(f"{dn}.{n}: punto mal formado {p}")
                    break
                per = p[0]
                if isinstance(per, int):
                    claves.append(per)
                elif isinstance(per, str) and re.match(r"^\d{4}-T[1-4]$", per):
                    claves.append(int(per[:4]) * 10 + int(per[-1]))
                else:
                    err(f"{dn}.{n}: periodo {per!r}: año o AAAA-Tn")
                    break
            if claves != sorted(set(claves)):
                err(f"{dn}.{n}: periodos desordenados o repetidos")
    for a in d.get("avisos", []):
        aviso("economia: " + a)


def validar_blog(d):
    if not isinstance(d, list):
        err("blog: debe ser una lista de entradas")
        return
    fechas = []
    for i, b in enumerate(d):
        dn = f"blog[{i}]"
        if not FECHA.match(b.get("fecha", "")):
            err(f"{dn}.fecha: AAAA-MM-DD")
        fechas.append(b.get("fecha"))
        texto(b.get("titulo"), dn + ".titulo")
        texto(b.get("entradilla"), dn + ".entradilla")
        if len(b.get("titulo", "")) > 110:
            err(f"{dn}.titulo: máximo 110 caracteres")
        secs = b.get("secciones") or []
        if not secs:
            err(f"{dn}: sin secciones")
        palabras = len(b.get("entradilla", "").split())
        for j, x in enumerate(secs):
            if not x.get("p"):
                err(f"{dn}.secciones[{j}]: sin párrafos")
            for t in x.get("p", []):
                texto(t, f"{dn}.secciones[{j}].p")
                palabras += len(t.split())
        if not 250 <= palabras <= 900:
            aviso(f"{dn}: {palabras} palabras (lo normal es entre 300 y 800)")
        fu = b.get("fuentes") or []
        if not fu:
            err(f"{dn}: sin fuentes")
        for f in fu:
            texto(f.get("t"), dn + ".fuentes.t")
            url_ok(f.get("url"), dn + ".fuentes.url")
        for k in b.get("temas", []):
            if k not in TEMAS:
                err(f"{dn}.temas: tema desconocido {k}")
    if len(fechas) != len(set(fechas)):
        err("blog: hay fechas repetidas (una entrada por día)")


def validar_ceutamelilla(d):
    if not FECHA.match(d.get("actualizado", "")):
        err("ceutamelilla.actualizado: formato AAAA-MM-DD")
    texto(d.get("intro"), "ceutamelilla.intro")
    vistos = set()
    claves = d.get("claves", [])
    if not claves:
        err("ceutamelilla: faltan las claves")
    for i, k in enumerate(claves):
        dn = f"ceutamelilla.claves[{k.get('id') or i}]"
        if not k.get("id") or k["id"] in vistos:
            err(f"{dn}: id vacío o repetido")
        vistos.add(k.get("id"))
        texto(k.get("t"), dn + ".t")
        texto(k.get("txt"), dn + ".txt")
        if len((k.get("txt") or "").split()) > 110:
            aviso(f"{dn}: más de 110 palabras; acórtalo")
        if not k.get("fuentes"):
            err(f"{dn}: necesita al menos una fuente")
        for f in k.get("fuentes", []):
            texto(f.get("t"), dn + ".fuentes.t")
            url_ok(f.get("url"), dn + ".fuentes.url")


def guardar(nombre, datos, por_linea=True):
    p = DATOS / f"{nombre}.json"
    if por_linea:
        cuerpo = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in datos)
        p.write_text("[\n" + cuerpo + "\n]\n", encoding="utf-8")
    else:
        p.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    datos = {n: cargar(n) for n in ["barridos", "presupuestos", "fechas", "glosario", "pendientes", "congreso",
                                    "gobiernos", "bulos", "balance"]}
    if not errores:
        validar_barridos(datos["barridos"])
        validar_presupuestos(datos["presupuestos"])
        validar_fechas(datos["fechas"])
        validar_glosario(datos["glosario"])
        validar_pendientes(datos["pendientes"])
        validar_congreso(datos["congreso"])
        validar_gobiernos(datos["gobiernos"])
        validar_bulos(datos["bulos"])
        validar_balance(datos["balance"])
        if (DATOS / "internacional.json").exists():
            datos["internacional"] = cargar("internacional")
            validar_internacional(datos["internacional"])
            guardar("internacional", datos["internacional"], por_linea=False)
        if (DATOS / "votaciones-xv.json").exists():
            validar_votaciones_xv(cargar("votaciones-xv"))
        if (DATOS / "economia.json").exists():
            validar_economia(cargar("economia"))
        if (DATOS / "blog.json").exists():
            validar_blog(cargar("blog"))
        if (DATOS / "ceutamelilla.json").exists():
            validar_ceutamelilla(cargar("ceutamelilla"))
    for nombre in ["barridos", "presupuestos", "fechas", "glosario", "pendientes", "congreso", "gobiernos", "bulos",
                   "balance", "internacional", "blog", "ceutamelilla"]:
        if datos.get(nombre) is not None or (DATOS / f"{nombre}.json").exists():
            comillas(datos[nombre] if datos.get(nombre) is not None else cargar(nombre), nombre)
    for a in avisos:
        print("AVISO:", a)
    for e in errores:
        print("ERROR:", e)
    if errores:
        sys.exit(1)
    guardar("barridos", datos["barridos"], por_linea=False)
    for n in ["presupuestos", "fechas", "glosario", "pendientes"]:
        guardar(n, datos[n])
    for n in ["congreso", "gobiernos", "bulos", "balance"]:
        guardar(n, datos[n], por_linea=False)
    print(f"OK: {len(datos['barridos'])} barridos, {len(datos['glosario'])} términos.")


if __name__ == "__main__":
    main()
