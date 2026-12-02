# Prepara los resultados de autobuses que usa Streamlit.

from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd


RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / "data" / "processed" / "bus_segments.csv"
SALIDA = RAIZ / "data" / "processed" / "analisis_buses"
ARCHIVO_RESUMEN = "resumen_rutas.csv"

MIN_RECORRIDOS = 10
MIN_MESES_REFERENCIA = 6
MIN_MESES_COMPARACION = 3

# segment_id ya incluye la ruta, el sentido y las dos paradas.
TRAMO = ["segment_id", "route_type", "stop_order"]
FRANJA = ["periodo", "day_of_week", "hour"]
COORDENADAS = ["from_latitude", "from_longitude", "to_latitude", "to_longitude"]
PARADAS = ["from_stop_id", "to_stop_id"]
TOTALES = ["trip_count", "minutos_observados", "minutos_referencia", "minutos_adicionales"]

# Leemos solo las columnas necesarias. "category" ahorra memoria en textos repetidos.
TIPOS = {
    "segment_id": "category",
    "route_type": "category",
    "stop_order": "int16",
    "route_id": "category",
    "direction": "category",
    "from_stop_id": "category",
    "to_stop_id": "category",
    "from_stop_name": "category",
    "to_stop_name": "category",
    "from_latitude": "float64",
    "from_longitude": "float64",
    "to_latitude": "float64",
    "to_longitude": "float64",
    "year": "int16",
    "month": "int8",
    "day_of_week": "int8",
    "hour": "int8",
    "distance_km": "float64",
    "avg_travel_time_min": "float64",
    "trip_count": "int32",
}

COLUMNAS_PERFIL = [
    "tramo", "periodo", "day_of_week", "hour", "trip_count",
    "minutos_observados", "minutos_referencia", "minutos_adicionales",
]


# Los códigos de ruta y parada se leen como texto para conservar los ceros iniciales.
def leer_resultado(ruta):
    tipos = dict.fromkeys(["route_id"] + PARADAS, "string")
    return pd.read_csv(ruta, dtype=tipos)


# Convierte los totales en minutos por recorrido y calcula el porcentaje adicional.
def calcular_indicadores(tabla):
    tabla["Promedio observado (min)"] = tabla["minutos_observados"] / tabla["trip_count"]
    tabla["Referencia (min)"] = tabla["minutos_referencia"] / tabla["trip_count"]
    tabla["Minutos adicionales"] = tabla["minutos_adicionales"] / tabla["trip_count"]
    tabla["Índice (%)"] = 100 * tabla["minutos_adicionales"] / tabla["minutos_referencia"]
    return tabla


# Sumamos los minutos y los recorridos antes de dividir para darles el mismo peso.
def indicadores_por_grupo(datos, columnas):
    totales = datos.groupby(columnas, as_index=False)[TOTALES].sum()
    return calcular_indicadores(totales)


def indicadores_por_tramo(datos):
    resumen = indicadores_por_grupo(datos, "tramo")
    meses = datos.groupby("tramo")["periodo"].nunique()
    resumen["Meses"] = resumen["tramo"].map(meses)
    return resumen


def indicadores_de_un_tramo(perfil):
    return calcular_indicadores(pd.DataFrame([perfil[TOTALES].sum()])).iloc[0]


# Compara dos horas del mismo día usando los meses en los que hay datos para ambas.
def comparar_horas(datos, primera, segunda):
    a = datos.loc[datos["hour"].eq(primera)]
    b = datos.loc[datos["hour"].eq(segunda)]
    meses = a.loc[a["periodo"].isin(b["periodo"]), "periodo"]
    if len(meses) < MIN_MESES_COMPARACION:
        return None, len(meses)

    resultados = []
    for grupo in [a, b]:
        comunes = grupo.loc[grupo["periodo"].isin(meses)]
        promedio = (comunes["minutos_observados"] / comunes["trip_count"]).mean()
        resultados.append((promedio, comunes["trip_count"].sum()))
    return resultados, len(meses)


# Busca paradas que estén conectadas por al menos dos rutas en el mismo orden.
def trayectos_compartidos(catalogo):
    cantidad_rutas = catalogo.groupby(PARADAS)["route_id"].transform("nunique")
    return catalogo.loc[cantidad_rutas.gt(1)]


# La comparación de rutas conserva el mismo mes, día de la semana y hora.
def franjas_compartidas(a, b):
    columnas = FRANJA + ["trip_count", "minutos_observados"]
    comunes = a[columnas].merge(b[columnas], on=FRANJA, suffixes=("_a", "_b"))
    meses = comunes.groupby(["day_of_week", "hour"])["periodo"].transform("nunique")
    return comunes.loc[meses.ge(MIN_MESES_COMPARACION)]


# Cada mes cuenta lo mismo para que el más concurrido no domine la comparación.
def tiempos_de_rutas(comunes):
    tiempo_a = (comunes["minutos_observados_a"] / comunes["trip_count_a"]).mean()
    tiempo_b = (comunes["minutos_observados_b"] / comunes["trip_count_b"]).mean()
    return tiempo_a, tiempo_b


# Junta observaciones comparables del mismo mes, día de la semana y hora.
def resumir_franjas(datos):
    datos["periodo"] = datos["year"].astype("int32") * 100 + datos["month"]

    # Multiplicamos cada promedio por los recorridos que representa.
    # La suma dividida por el total de recorridos da el promedio ponderado.
    datos["minutos_observados"] = datos["avg_travel_time_min"] * datos["trip_count"]
    columnas = TRAMO + FRANJA
    return datos.groupby(columnas, observed=True, sort=False, as_index=False)[
        ["trip_count", "minutos_observados"]
    ].sum()


# Usa un tiempo históricamente favorable del mismo tramo como referencia.
def calcular_referencias(franjas):
    franjas["promedio_min"] = franjas["minutos_observados"] / franjas["trip_count"]
    grupos = franjas.groupby(TRAMO, observed=True, sort=False)
    meses = grupos["periodo"].nunique()
    referencia = grupos["promedio_min"].quantile(0.25)
    referencias = pd.DataFrame({"meses_referencia": meses, "referencia_min": referencia})
    return referencias.loc[referencias["meses_referencia"] >= MIN_MESES_REFERENCIA].reset_index()


# Resume los tramos de cada ruta usando solo las franjas con datos suficientes.
def resumir_rutas(perfiles):
    resumen = perfiles.groupby("route_id", observed=True, as_index=False).agg(
        recorridos=("trip_count", "sum"),
        minutos_adicionales=("minutos_adicionales", "sum"),
        tramos=("tramo", "nunique"),
        meses=("periodo", "nunique"),
    )

    # Sumamos los minutos y los recorridos antes de dividir.
    # Así cada recorrido de tramo tiene el mismo peso.
    resumen["minutos_por_recorrido"] = resumen["minutos_adicionales"] / resumen["recorridos"]
    return resumen.sort_values("minutos_por_recorrido", ascending=False)


# Guarda el resumen general, el catálogo y los perfiles por separado.
def guardar_resultados(catalogo, perfiles, salida):
    salida.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=salida) as carpeta:
        temporal = Path(carpeta)
        for ruta, datos in perfiles.groupby("route_id", observed=True, sort=False):
            datos[COLUMNAS_PERFIL].to_csv(temporal / f"{ruta}.csv", index=False)
        catalogo.to_csv(temporal / "tramos.csv", index=False)
        resumen = resumir_rutas(perfiles)
        resumen.to_csv(temporal / ARCHIVO_RESUMEN, index=False)

        # Publicamos el catálogo al final, cuando los archivos por ruta están listos.
        for ruta in catalogo["route_id"].unique():
            nombre = f"{ruta}.csv"
            (temporal / nombre).replace(salida / nombre)
        (temporal / "tramos.csv").replace(salida / "tramos.csv")
        (temporal / ARCHIVO_RESUMEN).replace(salida / ARCHIVO_RESUMEN)


# Revisa el CSV, calcula las referencias y deja listas las tablas para la app.
def preparar_buses(entrada=ENTRADA, salida=SALIDA):
    if not entrada.is_file():
        print(f"No se encontró el CSV normalizado en {entrada}.")
        return False

    encabezado = pd.read_csv(entrada, nrows=0)
    faltantes = [columna for columna in TIPOS if columna not in encabezado]
    if faltantes:
        print("Faltan columnas del CSV: " + ", ".join(faltantes))
        return False

    print("Leyendo las columnas necesarias del CSV...", flush=True)
    datos = pd.read_csv(entrada, usecols=list(TIPOS), dtype=TIPOS)
    print(f"Filas de origen: {len(datos):,}", flush=True)

    # Dos distancias diferentes al metro pueden indicar caminos distintos.
    # Dejamos fuera todo ese grupo porque la fuente no identifica el camino.
    datos["distancia_m"] = (datos["distance_km"] * 1000).round()
    distancias = datos.groupby(TRAMO, observed=True)["distancia_m"].transform("nunique")
    comparables = distancias.eq(1) & datos["distancia_m"].gt(0)
    print(f"Filas excluidas por distancia ambigua o inválida: {(~comparables).sum():,}", flush=True)

    validas = (
        datos["avg_travel_time_min"].gt(0)
        & datos["avg_travel_time_min"].lt(float("inf"))
        & datos["trip_count"].gt(0)
    )
    print(f"Otras filas excluidas por tiempo o conteo inválido: {(comparables & ~validas).sum():,}", flush=True)
    datos = datos.loc[comparables & validas]

    # Guardamos la ubicación y las paradas para comparar rutas del mismo trayecto.
    columnas_catalogo = (
        TRAMO + ["route_id", "direction", "from_stop_name", "to_stop_name", "distance_km"]
        + PARADAS + COORDENADAS
    )
    catalogo = datos[columnas_catalogo].drop_duplicates(subset=TRAMO)
    franjas = resumir_franjas(datos)
    del datos

    con_recorridos = franjas["trip_count"].ge(MIN_RECORRIDOS)
    print(f"Franjas con menos de {MIN_RECORRIDOS} recorridos: {(~con_recorridos).sum():,}", flush=True)
    franjas = franjas.loc[con_recorridos].copy()

    referencias = calcular_referencias(franjas)
    if referencias.empty:
        print("Datos insuficientes para calcular referencias.")
        return False

    catalogo = catalogo.merge(referencias, on=TRAMO)
    catalogo = catalogo.sort_values(["route_id", "direction", "route_type", "stop_order", "segment_id"])
    catalogo["tramo"] = range(1, len(catalogo) + 1)
    print(f"Tramos con referencia: {len(catalogo):,}", flush=True)

    # Los minutos de cada columna son totales de todos los recorridos de la franja.
    # Así, la aplicación puede sumarlos antes de calcular promedios y porcentajes.
    perfiles = franjas.merge(catalogo[TRAMO + ["tramo", "route_id", "referencia_min"]], on=TRAMO)
    perfiles["minutos_referencia"] = perfiles["referencia_min"] * perfiles["trip_count"]
    exceso = perfiles["minutos_observados"] - perfiles["minutos_referencia"]
    perfiles["minutos_adicionales"] = exceso.clip(lower=0)

    guardar_resultados(catalogo, perfiles, salida)
    print(f"Guardadas {len(perfiles):,} franjas de {catalogo['route_id'].nunique()} rutas en {salida}.")
    return True


if __name__ == "__main__":
    if not preparar_buses():
        quit(1)
