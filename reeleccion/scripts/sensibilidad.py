"""
Genera data/sensibilidad.csv: cuánto se movió cada acción, en dólares CCL y en %, en la rueda
siguiente a las dos elecciones de 2025. Se le resta lo que explican los mercados emergentes
(EEM) y Brasil (EWZ).

    pba       08/09/2025, tras la derrota en la provincia de Buenos Aires (con el signo invertido)
    nacional  27/10/2025, tras el triunfo en las legislativas nacionales
    reaccion  promedio de las dos

Se usan elecciones y no el precio de Polymarket porque los cambios diarios de Polymarket no
explican los de ninguna acción de forma confiable (157 ruedas de 2026). Es un cálculo
único: no hace falta correrlo todos los días.

Uso:
    python scripts/sensibilidad.py
"""
import numpy as np
import pandas as pd

from actualizar_datos import ARG_DATOS, DATA, PESOS, en_fechas, historico, traer

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/"
ELECCIONES = {"pba": ("2025-09-08", -1), "nacional": ("2025-10-27", 1)}
DESDE = "2023-07-15"


def etf(ticker: str) -> pd.Series:
    r = traer(YAHOO + ticker, period1=1688169600, period2=1798000000, interval="1d")["chart"]["result"][0]
    fechas = pd.to_datetime(r["timestamp"], unit="s").strftime("%Y-%m-%d")
    return pd.Series(r["indicators"]["adjclose"][0]["adjclose"], index=fechas).dropna()


def main() -> None:
    ccl = pd.Series({f["fecha"]: (f["compra"] + f["venta"]) / 2
                     for f in traer(f"{ARG_DATOS}/cotizaciones/dolares/contadoconliqui")})
    mundo = [etf("EEM"), etf("EWZ")]
    dias = [d for d, _ in ELECCIONES.values()]
    filas = {}
    for t in PESOS:
        s = historico("stocks", t, DESDE)
        if s.index[0] > "2024-06-01":  # muy poca historia
            continue
        r = np.log(s / en_fechas(ccl, s.index)).diff()
        x = pd.concat([np.log(en_fechas(m, s.index)).diff() for m in mundo], axis=1)
        d = pd.concat([r, x], axis=1).drop(dias).dropna()
        b = np.linalg.lstsq(np.c_[np.ones(len(d)), d.iloc[:, 1:]], d.iloc[:, 0], rcond=None)[0]
        neto = 100 * (r - x @ b[1:])
        filas[t] = {k: neto[dia] * signo for k, (dia, signo) in ELECCIONES.items()}
    df = pd.DataFrame(filas).T
    df["reaccion"] = df.mean(axis=1)
    df.round(1).to_csv(DATA / "sensibilidad.csv", index_label="accion")
    print(df.round(1).sort_values("reaccion", ascending=False).to_string())


if __name__ == "__main__":
    main()
