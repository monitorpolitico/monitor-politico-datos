"""Descarga las series económicas de la sección “La economía en gráficos”.

Fuentes oficiales y abiertas, sin claves:
  - Eurostat (API de difusión, JSON-stat): PIB, renta por habitante, precios, alquiler en el IPC,
    vivienda, salario mínimo, sueldo medio, deuda y déficit.
  - INE (API Tempus): paro de la EPA e índice de precios de vivienda en alquiler (IPVA).

Escribe docs/datos/economia.json. Si una fuente falla, conserva la serie que ya había
y lo anota en “avisos”, para que un fallo puntual no borre ningún gráfico.

    python scripts/economia.py
"""
import datetime as dt
import json
import pathlib
import sys
import time
import urllib.parse
import urllib.request

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "docs" / "datos" / "economia.json"
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
INE = "https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/"
UA = {"User-Agent": "monitor-politico-datos (+https://github.com/monitorpolitico/monitor-politico-datos)"}


def baja(url, intentos=3):
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == intentos - 1:
                raise RuntimeError(f"{url}: {e}") from e
            time.sleep(5 * (i + 1))


def eurostat(tabla, **filtros):
    """Devuelve {(cod_dim1, cod_dim2, ...): valor} con las dimensiones que varían, y la fecha de actualización."""
    q = [(k, v) for k, vs in filtros.items() for v in (vs if isinstance(vs, (list, tuple)) else [vs])]
    j = baja(EUROSTAT + tabla + "?" + urllib.parse.urlencode(q))
    ids, tam = j["id"], j["size"]
    cods = [sorted(j["dimension"][d]["category"]["index"].items(), key=lambda x: x[1]) for d in ids]
    pasos = [1] * len(ids)
    for k in range(len(ids) - 2, -1, -1):
        pasos[k] = pasos[k + 1] * tam[k + 1]
    variables = [k for k in range(len(ids)) if tam[k] > 1 or ids[k] == "time"]
    out = {}
    for pos, v in j["value"].items():
        pos = int(pos)
        clave = []
        for k in range(len(ids)):
            i = (pos // pasos[k]) % tam[k]
            if k in variables:
                clave.append(cods[k][i][0])
        out[tuple(clave)] = v
    return out, (j.get("updated") or "")[:10]


def serie(datos, *fijos, per=lambda t: int(t)):
    """Extrae [[periodo, valor], ...] de un resultado de eurostat() fijando las dimensiones distintas del tiempo."""
    filas = [(per(k[-1]), v) for k, v in datos.items() if tuple(k[:-1]) == fijos and v is not None]
    return [list(x) for x in sorted(filas)]


def trimestre(t):  # "2007-Q3" -> "2007-T3"
    return t.replace("-Q", "-T")


def semestre_2(datos):  # salario mínimo: valor del segundo semestre (1 de julio) de cada año
    filas = {}
    for k, v in datos.items():
        a, s = k[-1].split("-")
        if v is not None and (s == "S2" or int(a) not in filas):
            filas[int(a)] = v
    return [[a, filas[a]] for a in sorted(filas)]


def ine(cod, trimestral=False):
    j = baja(INE + cod + "?nult=400")
    out = []
    for d in j["Data"]:
        if d.get("Valor") is None or d.get("Secreto"):
            continue
        if trimestral:
            q = {19: 1, 20: 2, 21: 3, 22: 4}.get(d["FK_Periodo"])
            if not q:
                raise RuntimeError(f"{cod}: periodo desconocido {d['FK_Periodo']}")
            out.append([f"{d['Anyo']}-T{q}", round(d["Valor"], 2)])
        else:
            out.append([d["Anyo"], round(d["Valor"], 3)])
    return sorted(out)


def ES(t):
    return f"https://ec.europa.eu/eurostat/databrowser/view/{t}/default/table?lang=es"


def INET(t):
    return f"https://www.ine.es/jaxiT3/Tabla.htm?t={t}"


def pib():
    d, act = eurostat("nama_10_gdp", geo=["ES", "EU27_2020"], na_item="B1GQ", unit="CLV_PCH_PRE")
    return {"t": "Crecimiento del PIB en volumen", "u": "% sobre el año anterior", "per": "A", "act": act,
            "fuente": {"t": "Eurostat, cuentas nacionales (nama_10_gdp)", "url": ES("nama_10_gdp")},
            "s": {"es": serie(d, "ES"), "ue": serie(d, "EU27_2020")}}


def renta():
    d, act = eurostat("prc_ppp_ind", geo="ES", na_item="VI_PPS_EU27_2020_HAB", ppp_cat="GDP")
    return {"t": "PIB por habitante en poder de compra (UE = 100)", "u": "índice, media de la UE = 100", "per": "A", "act": act,
            "fuente": {"t": "Eurostat, paridades de poder de compra (prc_ppp_ind)", "url": ES("prc_ppp_ind")},
            "s": {"es": serie(d)}}


def paro():
    s = {"total": ine("EPA452434", True), "jovenes": ine("EPA452436", True)}
    return {"t": "Tasa de paro (EPA)", "u": "% de la población activa", "per": "T", "act": "",
            "fuente": {"t": "INE, Encuesta de Población Activa (tabla 65334)", "url": INET(65334)}, "s": s}


def paro_ue():
    d, act = eurostat("une_rt_a", geo=["ES", "EU27_2020"], age="Y15-74", sex="T", unit="PC_ACT")
    return {"t": "Tasa de paro, España y media de la UE", "u": "% de la población activa de 15 a 74 años", "per": "A", "act": act,
            "fuente": {"t": "Eurostat, encuesta de población activa (une_rt_a)", "url": ES("une_rt_a")},
            "s": {"es": serie(d, "ES"), "ue": serie(d, "EU27_2020")}}


def precios():
    t, act = eurostat("prc_hicp_aind", geo="ES", coicop=["CP00", "CP041"], unit="RCH_A_AVG")
    i, _ = eurostat("prc_hicp_aind", geo="ES", coicop=["CP00", "CP041"], unit="INX_A_AVG")
    return {"t": "Precios de consumo (IPC armonizado)", "u": "% sobre el año anterior", "per": "A", "act": act,
            "fuente": {"t": "Eurostat, IPC armonizado (prc_hicp_aind)", "url": ES("prc_hicp_aind")},
            "s": {"ipc": serie(t, "CP00"), "alquiler": serie(t, "CP041"),
                  "ipc_i": serie(i, "CP00"), "alquiler_i": serie(i, "CP041")}}


def ipva():
    s = {"indice": ine("IPVA4962"), "tasa": ine("IPVA5016"), "nuevo": ine("IPVA9824"), "existente": ine("IPVA9823")}
    return {"t": "Índice de precios de vivienda en alquiler (IPVA)", "u": "% sobre el año anterior", "per": "A", "act": "",
            "fuente": {"t": "INE, Índice de Precios de Vivienda en Alquiler (tabla 59004)", "url": INET(59004)}, "s": s}


def vivienda():
    d, act = eurostat("prc_hpi_q", geo="ES", purchase="TOTAL", unit="I15_Q")
    return {"t": "Precio de la vivienda en compra", "u": "índice, 2015 = 100", "per": "T", "act": act,
            "fuente": {"t": "Eurostat con datos del INE, índice de precios de vivienda (prc_hpi_q)", "url": ES("prc_hpi_q")},
            "s": {"es": serie(d, per=trimestre)}}


def sueldos():
    m, act = eurostat("earn_mw_cur", geo="ES", currency="EUR")
    s, act2 = eurostat("nama_10_fte", geo="ES", unit="EUR")
    return {"t": "Salario mínimo y sueldo medio", "u": "euros brutos", "per": "A", "act": max(act, act2),
            "fuente": {"t": "Eurostat, salario mínimo (earn_mw_cur)", "url": ES("earn_mw_cur")},
            "fuente2": {"t": "Eurostat, sueldo medio por asalariado a jornada completa equivalente (nama_10_fte)", "url": ES("nama_10_fte")},
            "s": {"minimo_mes12": semestre_2(m), "medio_anual": serie(s)}}


def cuentas():
    d, act = eurostat("gov_10dd_edpt1", geo=["ES", "EU27_2020"], sector="S13", unit="PC_GDP", na_item=["GD", "B9"])
    return {"t": "Deuda y déficit públicos", "u": "% del PIB", "per": "A", "act": act,
            "fuente": {"t": "Eurostat, deuda y déficit de las administraciones públicas (gov_10dd_edpt1)", "url": ES("gov_10dd_edpt1")},
            "s": {"deuda_es": serie(d, "GD", "ES"), "deuda_ue": serie(d, "GD", "EU27_2020"),
                  "saldo_es": serie(d, "B9", "ES"), "saldo_ue": serie(d, "B9", "EU27_2020")}}


SERIES = {"pib": pib, "renta": renta, "paro": paro, "paro_ue": paro_ue, "precios": precios,
          "ipva": ipva, "vivienda": vivienda, "sueldos": sueldos, "cuentas": cuentas}


def main():
    try:
        viejo = json.loads(SALIDA.read_text())
    except FileNotFoundError:
        viejo = {"series": {}}
    nuevo = {"actualizado": dt.date.today().isoformat(), "series": {}, "avisos": []}
    for k, f in SERIES.items():
        try:
            s = f()
            vacias = [n for n, v in s["s"].items() if not v]
            if vacias:
                raise RuntimeError("sin datos en " + ", ".join(vacias))
            nuevo["series"][k] = s
            print(k, "ok", {n: f"{v[0][0]}–{v[-1][0]}" for n, v in s["s"].items()})
        except Exception as e:  # noqa: BLE001
            msg = f"{k}: {e}"
            print("ERROR", msg, file=sys.stderr)
            nuevo["avisos"].append(msg[:300])
            if k in viejo.get("series", {}):
                nuevo["series"][k] = viejo["series"][k]
    if not nuevo["series"]:
        sys.exit("No se ha podido descargar ninguna serie.")
    # no reescribir si solo cambia la fecha
    comparar = lambda d: json.dumps({**d, "actualizado": ""}, sort_keys=True)  # noqa: E731
    if viejo.get("series") and comparar(viejo) == comparar(nuevo):
        print("Sin cambios.")
        return
    SALIDA.write_text(json.dumps(nuevo, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("Guardado", SALIDA, f"({len(nuevo['series'])} series, {len(nuevo['avisos'])} avisos)")


if __name__ == "__main__":
    main()
