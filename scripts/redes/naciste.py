"""Prepara la publicación de la serie “Si naciste en…” con los datos de docs/datos/economia.json.

Calcula lo mismo que la calculadora de la sección de economía de la web y escribe
docs/redes/AAAA-MM-DD/spec.json. Todas las cifras salen de los datos: no se escriben a mano.

    python scripts/redes/naciste.py --fecha 2026-12-07 --variante claro [--anio 2003]

Sin --anio elige el siguiente año de la rotación que no se haya publicado hace poco
(mira docs/redes/publicaciones.json). Imprime el año elegido.
"""
import argparse
import datetime as dt
import json
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parents[2]
ECO = RAIZ / "docs" / "datos" / "economia.json"
PUB = RAIZ / "docs" / "redes" / "publicaciones.json"
# gente de 18 a 30 años, en un orden que no sea correlativo
ROTACION = [2000, 2005, 1998, 2003, 2007, 1996, 2001, 2006, 1999, 2004, 2008, 1997, 2002]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def nf(v, d=0):
    s = f"{abs(v):,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("−" if v < 0 and round(abs(v), d) else "") + s


def eur(v):
    return nf(round(v)) + " €"


def anual(pts):
    """Medias anuales de una serie; si es trimestral, solo años completos."""
    por = {}
    for p, v in pts:
        y = p if isinstance(p, int) else int(p[:4])
        por.setdefault(y, []).append(v)
    trim = not isinstance(pts[0][0], int)
    return {y: sum(vs) / len(vs) for y, vs in por.items() if not trim or len(vs) == 4}


def tramo(serie, anio, fin):
    y0 = max(anio, min(serie))
    yf = min(fin, max(serie))
    return y0, yf, serie[y0], serie[yf]


def elige_anio():
    try:
        pubs = json.loads(PUB.read_text())
    except FileNotFoundError:
        pubs = []
    usados = [p.get("anio") for p in pubs if p.get("tipo") == "naciste"][-len(ROTACION) + 1:]
    for a in ROTACION:
        if a not in usados:
            return a
    return ROTACION[0]


def fecha_larga(f):
    d = dt.date.fromisoformat(f)
    return f"{DIAS[d.weekday()]}, {d.day} de {MESES[d.month - 1]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", required=True)
    ap.add_argument("--variante", required=True, choices=["claro", "color", "oscuro"])
    ap.add_argument("--anio", type=int)
    a = ap.parse_args()
    anio = a.anio or elige_anio()
    S = json.loads(ECO.read_text())["series"]
    pr = S["precios"]["s"]
    ipc, alq = dict(map(tuple, pr["ipc_i"])), dict(map(tuple, pr["alquiler_i"]))
    fin = max(ipc)
    viv = anual(S["vivienda"]["s"]["es"])
    sue = dict(map(tuple, S["sueldos"]["s"]["medio_anual"]))
    smi = dict(map(tuple, S["sueldos"]["s"]["minimo_mes12"]))
    paro = anual(S["paro"]["s"]["jovenes"])

    def sube(serie):
        y0, yf, v0, vf = tramo(serie, anio, fin)
        return y0, yf, v0, vf, (vf / v0 - 1) * 100

    y0p, _, p0, pf, dp = sube(ipc)
    y0a, _, _, _, da = sube(alq)
    y0v, _, _, _, dv = sube(viv)
    y0s, _, s0, sf, ds = sube(sue)
    y0m, _, m0, mf, dm = sube(smi)
    y0j, yfj, j0, jf = tramo(paro, anio, fin)
    cien = 100 * pf / p0
    desde = lambda y: f" Desde {y}, el primer año con este dato." if y > anio else ""  # noqa: E731
    real = ((1 + ds / 100) / (1 + dp / 100) - 1) * 100
    compra = ("compra casi lo mismo que entonces" if abs(real) < 3 else
              f"compra un {nf(abs(real))}% {'más' if real > 0 else 'menos'} que entonces")

    claves = [
        {"icono": "vivienda", "etq": "Alquiler", "titular": f"El alquiler ha subido un {nf(da)}%",
         "txt": "Es lo que pagan de media quienes ya viven de alquiler, según el IPC. En los contratos nuevos la subida ha sido mayor." + desde(y0a),
         "fuente": "Eurostat, IPC armonizado"},
        {"icono": "vivienda", "etq": "Comprar casa", "titular": f"Comprar una casa cuesta un {nf(dv)}% más",
         "txt": "Precio medio de las viviendas nuevas y usadas que se venden." + desde(y0v),
         "fuente": "Eurostat con datos del INE"},
        {"icono": "trabajo", "etq": "Sueldos", "titular": f"El sueldo medio ha subido un {nf(ds)}%",
         "txt": f"De {eur(s0)} a {eur(sf)} brutos al año por un empleo a jornada completa." + desde(y0s),
         "claro": f"Los precios han subido un {nf(dp)}% en ese tiempo: con el sueldo medio se {compra}.",
         "fuente": "Eurostat"},
        {"icono": "dinero", "etq": "Salario mínimo", "titular": f"El salario mínimo ha subido un {nf(dm)}%",
         "txt": f"De {eur(m0)} a {eur(mf)} al mes, contando 12 pagas al año." + desde(y0m),
         "fuente": "Eurostat"},
        {"icono": "trabajo", "etq": "Paro joven", "titular": f"Paro de menores de 25: del {nf(j0, 1)}% al {nf(jf, 1)}%",
         "txt": "Media de los cuatro trimestres del año, según la Encuesta de Población Activa." + desde(y0j),
         "fuente": "INE, EPA"},
    ]
    grafico = {"tipo": "cifra", "valor": eur(cien), "unidad": f"por cada 100 € de {y0p}",
               "texto": f"Lo que costaba 100 € en {y0p} costaba {eur(cien)} en {fin}, según el IPC."}
    spec = {
        "serie": "naciste", "anio": anio,
        "fecha": fecha_larga(a.fecha),
        "portada": {"titular": f"Si naciste en {anio}, mira cuánto ha cambiado todo",
                    "sub": f"Alquiler, vivienda, sueldos y paro: de {anio} a {fin}, con datos oficiales.",
                    "grafico": grafico},
        "claves": claves,
        "cierre": {"titular": "Busca tu año en la web",
                   "txt": "En la sección de economía eliges el año en que naciste y lo comparas tú. Síguenos para entenderlo cada día.",
                   "web": "Enlace en la biografía",
                   "aviso": "Datos del INE y de Eurostat. Lo prepara una inteligencia artificial a partir de fuentes públicas."},
        "variante": a.variante,
        "instagram": {
            "texto": (f"Si naciste en {anio}: cuánto han subido el alquiler, la vivienda, los sueldos y el salario mínimo hasta {fin}, y cómo está el paro joven.\n\n"
                      "En la web puedes elegir tu año (enlace en la biografía). Datos del INE y de Eurostat. Contenido elaborado con IA a partir de fuentes públicas.\n\n"
                      "#alquiler #vivienda #sueldos #salariominimo #economía #España"),
            "alt": [f"Portada: si naciste en {anio}, mira cuánto ha cambiado todo. Lo que costaba 100 € en {y0p} cuesta {eur(cien)} en {fin}."]
                   + [f"{c['titular']}. {c['txt']}" for c in claves]
                   + ["Busca tu año en la web. Enlace en la biografía."],
        },
        "video": {"busqueda": f"si naciste en {anio}", "claves": "todas", "breve": True,
                  "compartir": "Mándaselo a alguien de tu quinta"},
        "tiktok": {
            "titulo": f"Si naciste en {anio}: cuánto han subido el alquiler, la vivienda y los sueldos",
            "texto": f"Si naciste en {anio}: así han cambiado el alquiler, la vivienda, los sueldos y el paro joven hasta {fin}, con datos oficiales. Busca tu año en la web (enlace en la biografía). #alquiler #vivienda #sueldos #economía",
        },
    }
    out = RAIZ / "docs" / "redes" / a.fecha / "spec.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n")
    print(anio, out.relative_to(RAIZ))


if __name__ == "__main__":
    main()
