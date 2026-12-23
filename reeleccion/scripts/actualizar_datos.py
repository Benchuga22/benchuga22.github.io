"""
Actualiza los datos de la página de probabilidad de reelección:

    data/diario.csv    una fila por día hábil desde mayo de 2026, cuando abrió el mercado de Polymarket
        polymarket     probabilidad de que Milei gane la presidencia, 0 a 1 (Polymarket)
        gd35           precio del Global 2035 en dólares MEP (data912)
        riesgo_pais    en puntos básicos (ArgentinaDatos)
        merval_usd     Merval en dólares CCL, estimado con una canasta de acciones (ver abajo)
    data/bonos.csv     precio de los Globales y Bonares en dólares MEP (data912)
    data/acciones.csv  precio en pesos de las acciones de la canasta, y el dólar CCL
    data/filtros.csv   por acción: precio promedio de octubre de 2023 en dólares CCL, llevado a las
                       acciones de hoy, y volumen diario promedio de las últimas 20 ruedas en dólares
    data/bonares.csv   precio del AO27 y el AO28 en dólares MEP (data912). No hay histórico
                       gratuito, así que se guarda el dato de cada día.

No encontré una serie diaria y gratuita del Merval. Se estima con 21 acciones del panel líder y
pesos fijos aproximados, llevada al nivel del índice. Contra 23 cierres publicados entre
el 11/09 y el 14/10 de 2026 la diferencia máxima fue de 0,7%.

Uso:
    python scripts/actualizar_datos.py
"""
import sys
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

DATA = Path(__file__).resolve().parent.parent / "data"
TZ_AR = ZoneInfo("America/Argentina/Buenos_Aires")
DESDE = "2026-05-01"

DATA912 = "https://data912.com"
ARG_DATOS = "https://api.argentinadatos.com/v1"
POLYMARKET = "https://data-api.polymarket.com/v2/prices-history"
# "Sí" en "Will Javier Milei win the 2027 Argentina presidential election?"
TOKEN = "113387238875096876242426408850350538617653375950929781131630585449348321994416"

PESOS = {"GGAL": 17, "YPFD": 17, "PAMP": 13, "BMA": 10, "TGSU2": 8, "CEPU": 7, "TXAR": 4,
         "ALUA": 4, "BBAR": 4, "SUPV": 4, "TRAN": 3, "EDN": 3, "TECO2": 3, "TGNO4": 3, "LOMA": 2,
         "COME": 2, "CRES": 2, "IRSA": 2, "BYMA": 2, "METR": 1, "VALO": 1}
BONOS = ["GD29", "GD30", "GD35", "GD38", "GD41", "GD46", "AL29", "AL30", "AL35", "AE38", "AL41"]
# Fecha base de la canasta y nivel en pesos que mejor ajusta a los 23 cierres del índice
BASE, NIVEL = "2026-09-11", 3_118_267


def traer(url: str, **params):
    r = requests.get(url, params=params, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
    r.raise_for_status()
    return r.json()


@lru_cache(maxsize=None)
def filas_data912(tipo: str, ticker: str) -> list:
    filas = traer(f"{DATA912}/historical/{tipo}/{ticker}")
    if not filas or "c" not in filas[0]:
        raise RuntimeError(f"data912 no devolvió el histórico de {ticker}: {str(filas)[:100]}")
    return filas


def historico(tipo: str, ticker: str, desde: str = "2026-04-01") -> pd.Series:
    """Cierres diarios de data912, corregidos por splits."""
    s = pd.Series({f["date"]: float(f["c"]) for f in filas_data912(tipo, ticker)}).sort_index()
    s = s[s.index >= desde]
    cambio = s / s.shift()
    for fecha, x in cambio[(cambio < 0.55) | (cambio > 1.9)].items():
        s[s.index < fecha] *= 1 / round(1 / x) if x < 1 else round(x)
    return s


def merval_usd(precios: pd.DataFrame, ccl: pd.Series) -> pd.Series:
    pesos = pd.Series(PESOS) / sum(PESOS.values())
    indice = (precios / precios.loc[BASE]).mul(pesos).sum(axis=1, min_count=len(PESOS)) * NIVEL
    return indice / en_fechas(ccl, indice.index)


def polymarket() -> pd.Series:
    r = traer(POLYMARKET, token_id=TOKEN, interval="max", bucket_seconds=86400)
    # cada punto es la medianoche UTC: las 21 hs del día anterior en Argentina
    return pd.Series({datetime.fromtimestamp(p["timestamp"], TZ_AR).strftime("%Y-%m-%d"): p["price"]
                      for p in r["data"]})


def en_fechas(s: pd.Series, fechas: pd.Index) -> pd.Series:
    """Lleva una serie a esas fechas con el último dato conocido, hasta 5 días atrás."""
    s = s[~s.index.duplicated(keep="last")].sort_index()
    s.index = pd.to_datetime(s.index)
    r = s.reindex(pd.to_datetime(fechas), method="ffill", tolerance=pd.Timedelta(days=5))
    r.index = fechas
    return r


def filtros(ccl: pd.Series) -> pd.DataFrame:
    filas = {}
    for t in PESOS:
        s = historico("stocks", t, "2023-10-01")
        piso = (s / en_fechas(ccl, s.index))[:"2023-10-31"]
        ultimas = sorted(filas_data912("stocks", t), key=lambda f: f["date"])[-20:]
        volumen = pd.Series({f["date"]: f["v"] * f["c"] for f in ultimas})
        filas[t] = {"piso_usd": piso.mean() if len(piso) >= 15 else None,
                    "volumen_usd": round((volumen / en_fechas(ccl, volumen.index)).mean())}
    return pd.DataFrame(filas).T


def actualizar_diario() -> None:
    bonos = pd.DataFrame({t: historico("bonds", t + "D") for t in BONOS}).sort_index()
    gd35 = bonos["GD35"].dropna()
    gd35 = gd35[gd35.index >= DESDE]
    precios = pd.DataFrame({t: historico("stocks", t) for t in PESOS}).sort_index().ffill()
    ccl = pd.Series({f["fecha"]: (f["compra"] + f["venta"]) / 2
                     for f in traer(f"{ARG_DATOS}/cotizaciones/dolares/contadoconliqui")})
    riesgo = pd.Series({f["fecha"]: f["valor"] for f in traer(f"{ARG_DATOS}/finanzas/indices/riesgo-pais")})
    df = pd.DataFrame({
        "polymarket": en_fechas(polymarket(), gd35.index).round(4),
        "gd35": gd35.round(2),
        "riesgo_pais": en_fechas(riesgo, gd35.index),
        "merval_usd": en_fechas(merval_usd(precios, ccl), gd35.index).round(1),
    }).dropna()
    df["riesgo_pais"] = df["riesgo_pais"].astype(int)
    ruta = DATA / "diario.csv"
    if ruta.exists() and len(df) < len(pd.read_csv(ruta)) - 5:
        raise RuntimeError(f"Llegaron sólo {len(df)} días, menos que los ya guardados.")
    df.to_csv(ruta, index_label="fecha")
    # mismas fechas que diario.csv, para que la página pueda cruzarlos
    bonos.ffill().loc[df.index].round(2).to_csv(DATA / "bonos.csv", index_label="fecha")
    acciones = precios.reindex(df.index, method="ffill").round(3)
    acciones.insert(0, "ccl", en_fechas(ccl, df.index).round(2))
    acciones.to_csv(DATA / "acciones.csv", index_label="fecha")
    filtros(ccl).astype({"volumen_usd": int}).to_csv(DATA / "filtros.csv", index_label="accion", float_format="%.4f")
    print(f"diario.csv: {len(df)} días. Último: {df.index[-1]} {df.iloc[-1].to_dict()}")


def actualizar_bonares() -> None:
    hoy = datetime.now(TZ_AR)
    if hoy.weekday() > 4 or hoy.hour < 17:
        print("bonares.csv: sólo se guarda de lunes a viernes después del cierre (17 hs).")
        return
    vivo = {f["symbol"]: f for f in traer(f"{DATA912}/live/arg_bonds")}
    a, b = vivo["AO27D"], vivo["AO28D"]
    if not (a["c"] > 0 and b["c"] > 0 and a["v"] > 0 and b["v"] > 0):
        raise RuntimeError("El AO27 o el AO28 no tienen operaciones hoy.")
    ruta, fecha = DATA / "bonares.csv", hoy.strftime("%Y-%m-%d")
    df = pd.read_csv(ruta, index_col="fecha")
    previo = df[df.index < fecha]
    if len(previo) and tuple(previo.iloc[-1]) == (a["c"], b["c"]):
        print("bonares.csv: mismos precios que la última rueda (¿feriado?), no se guarda.")
        return
    df.loc[fecha] = [a["c"], b["c"]]
    df.sort_index().to_csv(ruta)
    print(f"bonares.csv: {fecha} AO27 {a['c']} AO28 {b['c']}")


def main() -> int:
    errores = 0
    for paso in (actualizar_bonares, actualizar_diario):
        try:
            paso()
        except Exception as e:  # si una fuente falla, se guarda igual la otra
            print(f"ERROR en {paso.__name__}: {e}", file=sys.stderr)
            errores += 1
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
