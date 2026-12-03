# Normaliza el CSV de tramos de buses de la MTA con pandas.

import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

# Las rutas parten de la raíz del proyecto.
RAIZ = Path(__file__).resolve().parents[2]
ENTRADA = RAIZ / "data" / "raw" / "mta_bus_2023_2024.csv"
SALIDA = RAIZ / "data" / "processed"
NOMBRE_CSV = "bus_segments.csv"

FUENTE = "https://data.ny.gov/Transportation/MTA-Bus-Route-Segment-Speeds-2023-2024/58t6-89vi"
FILAS_POR_BLOQUE = 500000
KM_POR_MILLA = 1.609344

DIAS = {
    "monday": 1,
    "tuesday": 2,
    "wednesday": 3,
    "thursday": 4,
    "friday": 5,
    "saturday": 6,
    "sunday": 7,
}

COLUMNAS_ENTERAS = ["year", "month", "hour", "stop_order", "trip_count"]
COORDENADAS = ["from_latitude", "from_longitude", "to_latitude", "to_longitude"]
MEDIDAS = ["distance_km", "avg_travel_time_min", "avg_speed_kmh"]
CAMPOS_GEOGRAFICOS = [
    ("Timepoint Stop Georeference", "Timepoint Stop Latitude", "Timepoint Stop Longitude"),
    (
        "Next Timepoint Stop Georeference",
        "Next Timepoint Stop Latitude",
        "Next Timepoint Stop Longitude",
    ),
]
CLAVE_OBSERVACION = [
    "year", "month", "day_of_week", "hour", "route_id", "direction",
    "borough", "route_type", "stop_order", "from_stop_id", "to_stop_id",
]

# Los rangos se revisan sin borrar filas. Un límite en None indica que esa medida no tiene un máximo en este dataset.
RANGOS = {
    "year": (2023, 2024),
    "month": (1, 12),
    "day_of_week": (1, 7),
    "hour": (0, 23),
    "stop_order": (1, None),
    "trip_count": (0, None),
    "distance_km": (0, None),
    "avg_travel_time_min": (0, None),
    "avg_speed_kmh": (0, None),
    "from_latitude": (-90, 90),
    "from_longitude": (-180, 180),
    "to_latitude": (-90, 90),
    "to_longitude": (-180, 180),
}

RENAME_MAP = {
    "Year": "year",
    "Month": "month",
    "Day of Week": "day_of_week",
    "Hour of Day": "hour",
    "Route ID": "route_id",
    "Direction": "direction",
    "Borough": "borough",
    "Route Type": "route_type",
    "Stop Order": "stop_order",
    "Timepoint Stop ID": "from_stop_id",
    "Timepoint Stop Name": "from_stop_name",
    "Timepoint Stop Latitude": "from_latitude",
    "Timepoint Stop Longitude": "from_longitude",
    "Next Timepoint Stop ID": "to_stop_id",
    "Next Timepoint Stop Name": "to_stop_name",
    "Next Timepoint Stop Latitude": "to_latitude",
    "Next Timepoint Stop Longitude": "to_longitude",
    "Road Distance": "distance_km",
    "Average Travel Time": "avg_travel_time_min",
    "Average Road Speed": "avg_speed_kmh",
    "Bus Trip Count": "trip_count",
}

# Orden final de las columnas del dataset normalizado
FINAL_COLUMNS = [
    "year",
    "month",
    "day_of_week",
    "hour",
    "interval_min",
    "route_id",
    "direction",
    "borough",
    "route_type",
    "stop_order",
    "segment_id",
    "from_stop_id",
    "from_stop_name",
    "from_latitude",
    "from_longitude",
    "to_stop_id",
    "to_stop_name",
    "to_latitude",
    "to_longitude",
    "distance_km",
    "avg_travel_time_min",
    "avg_speed_kmh",
    "trip_count",
    "transport_mode",
    "is_weekend",
    "has_complete_coordinates",
]

# Solo se interpretan como nulo los campos vacios.
TIPOS_ORIGINALES = {columna: "string[python]" for columna in RENAME_MAP}
for original, final in RENAME_MAP.items():
    if final in COLUMNAS_ENTERAS:
        TIPOS_ORIGINALES[original] = "Int64"
    elif final in COORDENADAS + MEDIDAS:
        TIPOS_ORIGINALES[original] = "float64"

TIPOS_ORIGINALES["Timestamp"] = "string[python]"
for columna, _, _ in CAMPOS_GEOGRAFICOS:
    TIPOS_ORIGINALES[columna] = "string[python]"


# Lee el CSV por bloques para ahorrar memoria.
def leer_bloques(entrada, filas_por_bloque):
    return pd.read_csv(
        entrada,
        dtype=TIPOS_ORIGINALES,
        encoding="utf-8",
        keep_default_na=False,
        na_values=[""],
        chunksize=filas_por_bloque,
    )


# Busca filas que podrían repetirse, incluso en bloques distintos.
def buscar_posibles_duplicados(entrada, filas_por_bloque):
    huellas_por_bloque = []
    with leer_bloques(entrada, filas_por_bloque) as bloques:
        for bloque in bloques:
            faltantes = []
            for columna in TIPOS_ORIGINALES:
                if columna not in bloque.columns:
                    faltantes.append(columna)

            if faltantes:
                print("Faltan columnas del CSV: " + ", ".join(faltantes))
                return None

            # Las huellas ocupan menos memoria que una fila completa. Aquí solo se buscar posibles repetido ya que pueden haber huellas iguales.
            huellas_por_bloque.append(pd.util.hash_pandas_object(bloque, index=False))

    huellas = pd.concat(huellas_por_bloque)
    return huellas[huellas.duplicated(keep=False)].unique()


# Devuelve True si la fecha y las referencias de mapa coinciden con las otras columnas.
def comprobar_columnas_redundantes(bloque):
    tiempo = bloque[["Timestamp", "Year", "Month", "Hour of Day"]].drop_duplicates()
    fecha = pd.to_datetime(tiempo["Timestamp"], format="%Y %b %d %I:%M:%S %p", errors="coerce")
    coincide = (
        fecha.notna()
        & fecha.dt.year.eq(tiempo["Year"])
        & fecha.dt.month.eq(tiempo["Month"])
        & fecha.dt.hour.eq(tiempo["Hour of Day"])
        & fecha.dt.day.eq(1)
        & fecha.dt.minute.eq(0)
        & fecha.dt.second.eq(0)
    )
    if not (coincide.fillna(False) | tiempo["Timestamp"].isna()).all():
        print("Timestamp contiene valores que no coinciden con año, mes y hora.")
        return False

    # Se guarda la longitud primero, luego se comprueba con las dos columnas numéricas.Se permiten paradas sin referencia ni coordenadas.
    for referencia, latitud, longitud in CAMPOS_GEOGRAFICOS:
        puntos = bloque[[referencia, latitud, longitud]].drop_duplicates()
        valores = puntos[referencia].str.extract(r"^POINT\s*\(\s*(\S+)\s+([^\s)]+)\s*\)$")
        lon = pd.to_numeric(valores[0], errors="coerce")
        lat = pd.to_numeric(valores[1], errors="coerce")
        coincide = (
            lon.sub(puntos[longitud]).abs().le(1e-10)
            & lat.sub(puntos[latitud]).abs().le(1e-10)
        )
        if not (coincide.fillna(False) | puntos[referencia].isna()).all():
            print(f"{referencia} contiene puntos que no coinciden con las coordenadas.")
            return False

    return True


# Aplica los nombres, unidades y tipos de la convención acordados con el grupo.
def normalizar_bloque(bloque):
    datos = bloque[list(RENAME_MAP)].rename(columns=RENAME_MAP)

    # Las horas son locales de Nueva York.
    nombres_dia = datos["day_of_week"].str.strip().str.lower()
    dias = nombres_dia.map(DIAS)
    if (nombres_dia.notna() & dias.isna()).any():
        print("Day of Week contiene un día fuera del catálogo esperado.")
        return None
    datos["day_of_week"] = dias.astype("Int64")
    datos["interval_min"] = 60

    # Borough y Route Type ya están en inglés. Direction conserva el código de la fuente, por ejemplo N para norte y E para este.
    for columna in ["borough", "route_type"]:
        categoria = datos[columna].str.strip().str.lower()
        datos[columna] = categoria.str.replace(r"\s+", "_", regex=True).replace("", pd.NA)

    # La suma de cadenas conserva el nulo si falta algo.
    datos["segment_id"] = (
        datos["route_id"] + "|" + datos["direction"] + "|"
        + datos["from_stop_id"] + "|" + datos["to_stop_id"]
    )

    # Distancia y velocidad están en millas y mph. El tiempo original está en minutos y las coordenadas están en grados decimales WGS84.
    datos["distance_km"] = datos["distance_km"] * KM_POR_MILLA
    datos["avg_speed_kmh"] = datos["avg_speed_kmh"] * KM_POR_MILLA
    datos[COORDENADAS + MEDIDAS] = datos[COORDENADAS + MEDIDAS].astype("Float64")

    datos["transport_mode"] = "bus"
    datos["is_weekend"] = datos["day_of_week"].isin([6, 7]).astype("boolean")
    datos.loc[datos["day_of_week"].isna(), "is_weekend"] = pd.NA
    datos["has_complete_coordinates"] = datos[COORDENADAS].notna().all(axis=1)

    return datos[FINAL_COLUMNS]


# Cuenta los valores fuera de los rangos válidos.
def contar_fuera_de_rango(datos):
    conteos = {}
    for columna, (minimo, maximo) in RANGOS.items():
        valores = datos[columna]
        fuera = valores.lt(minimo) | valores.eq(float("inf"))
        if maximo is not None:
            fuera = fuera | valores.gt(maximo)
        conteos[columna] = int(fuera.sum())
    return pd.Series(conteos, dtype="int64")


# Guarda el tipo, la unidad y el origen de cada columna.
def escribir_diccionario(ruta):
    filas = [
        ("year", "Int64", "año", "Año del registro (2023 o 2024).", "Year", "Conversión a entero."),
        ("month", "Int64", "mes", "Mes del registro (1-12).", "Month", "Conversión a entero."),
        ("day_of_week", "Int64", "día", "Día de la semana: 1=lunes, ..., 7=domingo.", "Day of Week", "Mapeo de nombre a entero."),
        ("hour", "Int64", "hora", "Hora local del intervalo (0-23).", "Hour of Day", "Conversión a entero."),
        ("interval_min", "int64", "minutos", "Duración del intervalo horario.", "(derivada)", "Constante 60."),
        ("route_id", "string", "-", "Identificador de la ruta de bus.", "Route ID", "Se conserva como texto."),
        ("direction", "string", "-", "Sentido original de la ruta: E, N, S o W.", "Direction", "Se conserva el sentido original."),
        (
            "borough", "string", "-", "Distrito de la ruta.",
            "Borough", "Minúsculas y snake_case. Ejemplo: Staten Island → staten_island.",
        ),
        (
            "route_type", "string", "-", "Tipo de servicio de la ruta.",
            "Route Type", "Minúsculas y snake_case. Ejemplo: School Limited → school_limited.",
        ),
        ("stop_order", "Int64", "orden", "Orden de la parada inicial dentro del recorrido.", "Stop Order", "Conversión a entero."),
        ("segment_id", "string", "-", "Identificador del tramo físico: route_id|direction|from_stop_id|to_stop_id.", "(derivada)", "Construido a partir de ruta, sentido y paradas."),
        ("from_stop_id", "string", "-", "Identificador de la parada inicial del tramo.", "Timepoint Stop ID", "Se conserva como texto."),
        ("from_stop_name", "string", "-", "Nombre de la parada inicial. Puede ser nulo.", "Timepoint Stop Name", "Sin imputación."),
        ("from_latitude", "Float64", "grados decimales", "Latitud WGS84 de la parada inicial.", "Timepoint Stop Latitude", "Sin cambios."),
        ("from_longitude", "Float64", "grados decimales", "Longitud WGS84 de la parada inicial.", "Timepoint Stop Longitude", "Sin cambios."),
        ("to_stop_id", "string", "-", "Identificador de la parada final del tramo.", "Next Timepoint Stop ID", "Se conserva como texto."),
        ("to_stop_name", "string", "-", "Nombre de la parada final. Puede ser nulo.", "Next Timepoint Stop Name", "Sin imputación."),
        ("to_latitude", "Float64", "grados decimales", "Latitud WGS84 de la parada final.", "Next Timepoint Stop Latitude", "Sin cambios."),
        ("to_longitude", "Float64", "grados decimales", "Longitud WGS84 de la parada final.", "Next Timepoint Stop Longitude", "Sin cambios."),
        ("distance_km", "Float64", "km", "Distancia del tramo en kilómetros.", "Road Distance", "millas × 1.609344."),
        ("avg_travel_time_min", "Float64", "min", "Tiempo promedio de recorrido del tramo en minutos.", "Average Travel Time", "Sin cambios (la fuente ya está en minutos)."),
        ("avg_speed_kmh", "Float64", "km/h", "Velocidad promedio del tramo en km/h.", "Average Road Speed", "mph × 1.609344."),
        ("trip_count", "Int64", "viajes", "Cantidad de viajes observados en el tramo/intervalo.", "Bus Trip Count", "Conversión a entero."),
        ("transport_mode", "string", "-", "Medio de transporte. Para este dataset siempre es bus.", "(derivada)", "Constante 'bus'."),
        ("is_weekend", "boolean", "-", "Verdadero si day_of_week es sábado (6) o domingo (7).", "(derivada)", "day_of_week in {6,7}."),
        ("has_complete_coordinates", "bool", "-", "Verdadero si las cuatro coordenadas (from/to lat/lon) no son nulas.", "(derivada)", "Notnull en las cuatro coordenadas."),
    ]

    df = pd.DataFrame(
        filas,
        columns=[
            "column_name", "dtype", "unit", "description",
            "source_column", "transformation",
        ],
    )
    df.to_csv(ruta, index=False, encoding="utf-8")

def escribir_registro(ruta, entrada, filas_antes, filas_despues, viajes_antes, viajes_despues, nulos_antes, nulos_despues, fuera_de_rango, coordenadas_incompletas):
    registro = [
        "Normalización de tramos de buses",
        f"Entrada: {entrada}",
        f"Fuente: {FUENTE}",
        f"Filas originales: {filas_antes:,}",
        f"Filas finales: {filas_despues:,}",
        f"Duplicados exactos eliminados: {filas_antes - filas_despues:,}",
        f"Viajes representados antes: {viajes_antes:,}",
        f"Viajes representados después: {viajes_despues:,}",
        f"Filas finales con coordenadas incompletas: {coordenadas_incompletas:,}",
        "",
        "Nulos en el CSV original por columna",
        nulos_antes.to_string(),
        "",
        "Nulos en el CSV final por columna",
        nulos_despues.to_string(),
        "",
        "Valores fuera de rango en el CSV final por columna",
        fuera_de_rango.to_string(),
    ]
    ruta.write_text("\n".join(registro) + "\n", encoding="utf-8")


# Escribe las reglas de limpieza y las conversiones de unidades.
def escribir_transformaciones(ruta):
    clave = ", ".join(f"`{columna}`" for columna in CLAVE_OBSERVACION)
    ruta.write_text(
        "# Transformaciones de bus_segments\n\n"
        f"Fuente: [MTA Bus Route Segment Speeds 2023-2024]({FUENTE}).\n\n"
        f"- Clave de observación: {clave}. La clave admite variantes. "
        "Se conserva la primera aparición de cada fila exacta de origen y se mantienen "
        "las filas de la misma clave que difieren en algún dato.\n"
        "- Hora local de Nueva York (America/New_York), intervalos de 60 minutos "
        "y día semanal del 1 (lunes) al 7 (domingo). Se omite `Timestamp` tras "
        "validar que, cuando está presente, identifica el intervalo mensual y horario.\n"
        "- Se conserva el sentido original: N = norte, S = sur, E = este, W = oeste. "
        "Distrito y tipo de ruta se escriben en minúsculas y snake_case.\n"
        "- `segment_id` une ruta, sentido y paradas con `|`. "
        "Los identificadores se leen como texto y conservan los ceros iniciales.\n"
        "- La distancia original está en millas y la velocidad en mph; ambas se "
        "multiplican por 1.609344. El tiempo promedio original ya está en minutos.\n"
        "- Las coordenadas se conservan en grados decimales WGS84. "
        "Se omiten las referencias POINT tras comprobar que coinciden con las coordenadas.\n"
        "- Se conservan los nulos como campos vacíos. Se revisan rangos y negativos "
        "y se conservan las observaciones, incluidas las velocidades bajas.\n"
        "- El resultado usa CSV UTF-8 con coma, punto decimal y booleanos true/false. "
        "Al volver a leerlo con pandas, usa "
        "`dtype={'route_id': 'string', 'from_stop_id': 'string', 'to_stop_id': 'string'}` "
        "y `keep_default_na=False, na_values=['']` para interpretar solo los campos vacíos como nulos.\n",
        encoding="utf-8",
    )


# Coordina el proceso y guarda las salidas si todo el proceso termina bien.
def normalizar(entrada, salida, filas_por_bloque=FILAS_POR_BLOQUE):
    if not entrada.is_file():
        print(f"No se encontró {entrada}. Usa --entrada con la ruta del CSV.")
        return False

    nombres = [
        NOMBRE_CSV,
        "bus_segments_data_dictionary.csv",
        "bus_segments_quality_report.txt",
        "bus_segments_transformations.md",
    ]
    if entrada.resolve() in [(salida / nombre).resolve() for nombre in nombres]:
        print("El CSV original debe tener una ruta distinta de las salidas.")
        return False

    print("Buscando filas repetidas en el CSV original...", flush=True)
    posibles_duplicados = buscar_posibles_duplicados(entrada, filas_por_bloque)
    if posibles_duplicados is None:
        return False

    candidatos_vistos = None
    filas_antes = filas_despues = 0
    viajes_antes = viajes_despues = 0
    coordenadas_incompletas = 0
    nulos_antes = pd.Series(0, index=list(TIPOS_ORIGINALES), dtype="int64")
    nulos_despues = pd.Series(0, index=FINAL_COLUMNS, dtype="int64")
    fuera_de_rango = pd.Series(0, index=list(RANGOS), dtype="int64")

    # Se preparan las salidas en una carpeta temporal para que un error  de lectura o validación no deje un CSV final escrito a medias.
    salida.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=salida) as carpeta_temporal:
        temporal = Path(carpeta_temporal)
        with (temporal / NOMBRE_CSV).open("w", encoding="utf-8", newline="") as csv:
            pd.DataFrame(columns=FINAL_COLUMNS).to_csv(csv, index=False)
            with leer_bloques(entrada, filas_por_bloque) as bloques:
                for numero, bloque in enumerate(bloques, start=1):
                    filas_antes += len(bloque)
                    viajes_antes += int(bloque["Bus Trip Count"].sum())
                    nulos_antes = nulos_antes.add(bloque.isna().sum(), fill_value=0)

                    huellas = pd.util.hash_pandas_object(bloque, index=False)
                    candidatos = bloque.loc[huellas.isin(posibles_duplicados)]
                    if not candidatos.empty:
                        comprobados = pd.concat([candidatos_vistos, candidatos])
                        repetidos = comprobados.index[comprobados.duplicated()]
                        bloque = bloque.drop(index=repetidos)
                        candidatos_vistos = comprobados.drop(index=repetidos)

                    if not comprobar_columnas_redundantes(bloque):
                        return False

                    datos = normalizar_bloque(bloque)
                    if datos is None:
                        return False

                    filas_despues += len(datos)
                    viajes_despues += int(datos["trip_count"].sum())
                    nulos_despues += datos.isna().sum()
                    fuera_de_rango += contar_fuera_de_rango(datos)
                    coordenadas_incompletas += int((~datos["has_complete_coordinates"]).sum())

                    for columna in ["is_weekend", "has_complete_coordinates"]:
                        datos[columna] = datos[columna].map({True: "true", False: "false"})
                    datos.to_csv(csv, header=False, index=False)
                    print(f"Bloque {numero}: {len(datos):,} filas escritas", flush=True)

        escribir_diccionario(temporal / nombres[1])
        escribir_registro(
            temporal / nombres[2], entrada, filas_antes, filas_despues,
            viajes_antes, viajes_despues, nulos_antes, nulos_despues,
            fuera_de_rango, coordenadas_incompletas,
        )
        escribir_transformaciones(temporal / nombres[3])
        for nombre in nombres:
            (temporal / nombre).replace(salida / nombre)

    print(f"Guardadas {filas_despues:,} filas en {salida / NOMBRE_CSV}")
    return True


# Lee las rutas que se pasan al ejecutar el script.
def main():
    parser = argparse.ArgumentParser(description="Normaliza el CSV de tramos de buses de la MTA.")
    parser.add_argument(
        "--entrada", type=Path, default=Path(os.environ.get("MTA_BUS_CSV", ENTRADA)),
        help="CSV original. También se admite la variable MTA_BUS_CSV.",
    )
    parser.add_argument("--salida", type=Path, default=SALIDA, help="Carpeta de salida.")
    argumentos = parser.parse_args()
    # El código de salida 1 indica que el proceso se detuvo por un error.
    if not normalizar(argumentos.entrada, argumentos.salida):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
