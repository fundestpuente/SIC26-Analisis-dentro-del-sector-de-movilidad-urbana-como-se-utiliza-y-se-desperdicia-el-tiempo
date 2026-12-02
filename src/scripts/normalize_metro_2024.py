# Descarga las entradas oficiales del metro ya sumadas por fecha, hora y distrito.
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd

URL = "https://data.ny.gov/resource/wujg-7c2s.csv"
SALIDA = Path(__file__).resolve().parents[2] / "data" / "processed" / "metro_entradas_2024.csv"
DISTRITOS_METRO = {"Bronx", "Brooklyn", "Manhattan", "Queens"}


def descargar_mes(mes):
    desde = f"2024-{mes:02d}-01"
    hasta = f"2024-{mes + 1:02d}-01" if mes < 12 else "2025-01-01"
    consulta = {
        "$select": "transit_timestamp,borough,sum(ridership) as ridership",
        "$where": (
            f"transit_mode='subway' AND transit_timestamp >= '{desde}T00:00:00' "
            f"AND transit_timestamp < '{hasta}T00:00:00'"
        ),
        "$group": "transit_timestamp,borough",
        "$order": "transit_timestamp,borough",
        "$limit": 5000,
    }
    with urlopen(f"{URL}?{urlencode(consulta)}", timeout=60) as descarga:
        return pd.read_csv(descarga, parse_dates=["transit_timestamp"])


def preparar_metro():
    meses = []
    for mes in range(1, 13):
        print(f"Descargando metro de 2024, mes {mes:02d}...", flush=True)
        try:
            meses.append(descargar_mes(mes))
        except (OSError, ValueError) as error:
            print(f"No se pudo leer el mes {mes:02d}: {error}")
            return False

    datos = pd.concat(meses, ignore_index=True)
    # En marzo se salta una hora por el cambio de horario. En noviembre se repite una etiqueta.
    horas = pd.date_range("2024-01-01", "2025-01-01", freq="h", inclusive="left",
                          tz="America/New_York").tz_localize(None).unique()
    esperadas = pd.MultiIndex.from_product([horas, sorted(DISTRITOS_METRO)])
    presentes = pd.MultiIndex.from_frame(datos[["transit_timestamp", "borough"]])
    if (not presentes.is_unique or len(presentes) != len(esperadas)
            or not esperadas.isin(presentes).all()
            or not (datos["ridership"].ge(0) & datos["ridership"].lt(float("inf"))).all()):
        print("El metro no trae todas las horas y distritos de 2024. Revisa la descarga oficial.")
        return False

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=SALIDA.parent) as temporal:
        archivo = Path(temporal) / SALIDA.name
        datos.to_csv(archivo, index=False)
        archivo.replace(SALIDA)
    print(f"Guardadas {len(datos):,} filas en {SALIDA}.")
    return True


if __name__ == "__main__":
    if not preparar_metro():
        quit(1)
