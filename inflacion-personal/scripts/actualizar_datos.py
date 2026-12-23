"""
Actualiza los datos de la calculadora de inflación personal:

    data/indices.csv  índices de precios por región y categoría (INDEC, dic 2016 = 100)
    data/dolar.csv    dólar mayorista, promedio mensual (BCRA, Com. "A" 3500)

El INDEC abre la división 04 (vivienda) en alquiler (04.1.1) y electricidad, gas y otros
combustibles (04.5), pero sólo por región. Con eso y los ponderadores oficiales
(data/ponderadores.csv, de ponderadores_ipc.xls) se calcula acá:

    04r       resto de la división 04 (expensas, agua, mantenimiento): por diferencia
    Nacional  04.1.1, 04.5 y 04r: promedio de las seis regiones con el peso que el
              INDEC le da a cada una (Metodología n.º 32, cuadro 6)

Todo lo demás es el dato publicado, sin cambios.

Uso:
    python scripts/actualizar_datos.py
"""
import io
import sys
from pathlib import Path

import pandas as pd
import requests

INDEC = "https://www.indec.gob.ar/ftp/cuadros/economia/"
BCRA = "https://api.bcra.gob.ar/estadisticas/v4.0/monetarias/5"
DATA = Path(__file__).resolve().parent.parent / "data"
DESDE = 202101  # un año antes de 2022, para tener la variación interanual desde el inicio

DIVISIONES = [f"{i:02d}" for i in range(1, 13)]
REGIONES = {"GBA": 0.447, "Pampeana": 0.342, "Noreste": 0.045,
            "Noroeste": 0.069, "Cuyo": 0.052, "Patagonia": 0.046}
VIVIENDA = ["04.1.1", "04.5", "04r"]
COLUMNAS = ["0", *DIVISIONES[:3], *VIVIENDA, *DIVISIONES[4:]]


def traer_ipc(archivo: str) -> pd.DataFrame:
    """Baja un CSV del INDEC y lo devuelve con índice (región, período) y una columna por código."""
    r = requests.get(INDEC + archivo, timeout=90)
    r.raise_for_status()
    df = pd.read_csv(io.BytesIO(r.content), sep=";", decimal=",", encoding="latin-1",
                     dtype={"Codigo": str}, na_values=["NA"])
    df = df[df["Codigo"].isin(["0", *DIVISIONES, "04.1.1", "04.5"]) & (df["Periodo"] >= DESDE)]
    return df.pivot(index=["Region", "Periodo"], columns="Codigo", values="Indice_IPC").astype(float)


def armar_indices(div: pd.DataFrame, aper: pd.DataFrame, pond: pd.DataFrame) -> pd.DataFrame:
    df = div.join(aper[["04.1.1", "04.5"]])
    for reg in REGIONES:
        w, x = pond[reg], df.loc[[reg]]
        resto = w["04"] - w["04.1.1"] - w["04.5"]
        df.loc[[reg], "04r"] = (
            w["04"] * x["04"] - w["04.1.1"] * x["04.1.1"] - w["04.5"] * x["04.5"]) / resto

    total = sum(REGIONES.values())
    for c in VIVIENDA:
        nac = sum(df.loc[reg, c] * peso for reg, peso in REGIONES.items()) / total
        for periodo, valor in nac.items():
            df.loc[("Nacional", periodo), c] = valor
    return df


def controlar(df: pd.DataFrame, pond: pd.DataFrame) -> None:
    """Corta si falta algo o si los ponderadores ya no reproducen el nivel general publicado."""
    esperadas = {"Nacional", *REGIONES}
    if set(df.index.get_level_values(0)) != esperadas:
        raise RuntimeError("Cambiaron las regiones en los archivos del INDEC.")
    periodos = {reg: list(df.loc[reg].index) for reg in esperadas}
    if any(p != periodos["Nacional"] for p in periodos.values()):
        raise RuntimeError("Las regiones no tienen los mismos meses.")
    fechas = pd.PeriodIndex([str(p) for p in periodos["Nacional"]], freq="M")
    if list(fechas) != list(pd.period_range(str(DESDE), fechas[-1], freq="M")):
        raise RuntimeError("Faltan meses en la serie.")
    if df[[*COLUMNAS, "04"]].isna().any().any() or (df[COLUMNAS] <= 0).any().any():
        raise RuntimeError("Hay índices vacíos o no positivos.")
    for reg in REGIONES:
        x = df.loc[reg]
        calculado = sum(pond.loc[d, reg] * x[d] for d in DIVISIONES)
        if (calculado / x["0"] - 1).abs().max() > 0.002:
            raise RuntimeError(
                f"{reg}: los ponderadores no reproducen el nivel general. "
                "Puede que el INDEC haya cambiado la canasta; hay que actualizar ponderadores.csv.")


def traer_dolar(hasta: int) -> pd.Series:
    r = requests.get(BCRA, params={"desde": f"{str(DESDE)[:4]}-01-01", "limit": 3000},
                     headers={"Accept": "application/json"}, timeout=60)
    r.raise_for_status()
    detalle = pd.DataFrame(r.json()["results"][0]["detalle"])
    s = detalle.groupby(detalle["fecha"].str[:7].str.replace("-", "").astype(int))["valor"].mean()
    s.index.name = "periodo"
    return s[(s.index >= DESDE) & (s.index <= hasta)].round(4)


def main() -> int:
    pond = pd.read_csv(DATA / "ponderadores.csv", dtype={"codigo": str}).set_index("codigo")
    df = armar_indices(traer_ipc("serie_ipc_divisiones.csv"),
                       traer_ipc("serie_ipc_aperturas.csv"), pond)
    controlar(df, pond)
    ultimo = int(df.index.get_level_values(1).max())

    dolar = traer_dolar(ultimo)
    if list(dolar.index) != list(df.loc["Nacional"].index):
        raise RuntimeError("Los meses del dólar no coinciden con los del IPC.")

    salida = df[COLUMNAS].round(4).rename_axis(["region", "periodo"])
    salida.to_csv(DATA / "indices.csv", lineterminator="\n")
    dolar.rename("promedio").to_csv(DATA / "dolar.csv", lineterminator="\n")
    print(f"{len(salida)} filas, último mes {ultimo}. Dólar promedio: {dolar.iloc[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
