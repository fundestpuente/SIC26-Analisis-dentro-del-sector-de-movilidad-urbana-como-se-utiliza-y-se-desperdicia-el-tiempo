# Usa la encuesta para comparar viajes de personas en condiciones parecidas.

from pathlib import Path

import pandas as pd


RAIZ = Path(__file__).resolve().parents[1]
ENCUESTA = RAIZ / "data" / "processed" / "mobility_trips.csv"
MAPA_DISTRITOS = RAIZ / "data" / "reference" / "nyc_boroughs.geojson"
MIN_VIAJES = 20
MIN_VIAJES_EFECTIVOS = 10
MAX_PESO_INDIVIDUAL = 0.25
MINUTOS_EN_UN_DIA = 24 * 60

DISTRITOS = {
    "bronx": "Bronx", "brooklyn": "Brooklyn", "manhattan": "Manhattan",
    "queens": "Queens", "staten_island": "Staten Island",
}
MODOS = {
    "bus": "Bus", "subway": "Metro", "car": "Auto", "walking": "A pie",
    "bicycle": "Bicicleta", "train": "Tren", "taxi": "Taxi",
    "ride_hailing": "Auto por aplicación", "ferry": "Ferry",
    "motorcycle": "Motocicleta", "other": "Otros",
}
DISTANCIAS = {
    "Menos de 1 km": (0, 1),
    "De 1 a menos de 3 km": (1, 3),
    "De 3 a menos de 5 km": (3, 5),
    "De 5 a menos de 10 km": (5, 10),
    "10 km o más": (10, float("inf")),
}
COLUMNAS = [
    "year", "day_of_week", "hour", "origin_borough", "destination_borough",
    "transport_mode", "transport_mode_detail", "travel_time_min", "distance_km",
    "survey_weight", "is_unlinked_trip", "is_synthetic_leg",
    "is_complete_trip_survey", "flag_mode", "flag_duration", "flag_distance",
]


# Cada persona puede tener un viaje completo y también sus partes sueltas.
# Nos quedamos con el viaje completo para evitar contar ambas versiones.
def cargar_encuesta(archivo):
    encabezado = pd.read_csv(archivo, nrows=0)
    faltantes = [columna for columna in COLUMNAS if columna not in encabezado]
    if faltantes:
        return None, faltantes

    datos = pd.read_csv(archivo, usecols=COLUMNAS)
    completos = (
        datos["is_unlinked_trip"].eq(False)
        & datos["is_synthetic_leg"].eq(False)
        & datos["is_complete_trip_survey"].eq(True)
        & datos["flag_mode"].eq(False)
        & datos["survey_weight"].gt(0)
        & datos["survey_weight"].lt(float("inf"))
        & datos["transport_mode"].isin(MODOS)
    )
    return datos.loc[completos], []


# El mapa muestra qué parte de los viajes de esta franja empieza en cada distrito.
def resumir_origenes(franja):
    de_nueva_york = franja.loc[franja["origin_borough"].isin(DISTRITOS)]
    resumen = de_nueva_york.groupby("origin_borough", as_index=False).agg(
        viajes=("survey_weight", "size"), peso=("survey_weight", "sum")
    )
    resumen["proporcion"] = resumen["peso"] / resumen["peso"].sum()
    return resumen


# Sumamos los pesos para estimar qué parte de los viajes representa cada grupo.
def resumir_actividad(datos, grupos):
    resumen = datos.groupby(grupos, as_index=False).agg(
        viajes=("survey_weight", "size"), peso=("survey_weight", "sum")
    )
    resumen["porcentaje"] = 100 * resumen["peso"] / resumen["peso"].sum()
    return resumen


def duracion_valida(datos):
    # Para comparar desplazamientos de un día usamos duraciones positivas menores a 24 horas.
    return (
        datos["flag_duration"].eq(False)
        & datos["travel_time_min"].gt(0)
        & datos["travel_time_min"].lt(MINUTOS_EN_UN_DIA)
    )


# El promedio de duración solo usa viajes con una duración válida.
def resumir_duraciones(datos, grupos):
    viajes = datos.loc[duracion_valida(datos)].copy()
    viajes["minutos_con_peso"] = viajes["travel_time_min"] * viajes["survey_weight"]
    resumen = viajes.groupby(grupos, as_index=False).agg(
        viajes=("travel_time_min", "size"),
        minutos_con_peso=("minutos_con_peso", "sum"),
        peso=("survey_weight", "sum"),
    )
    resumen["promedio_min"] = resumen["minutos_con_peso"] / resumen["peso"]
    return resumen


# Para comparar tiempos, usamos viajes entre los mismos distritos y de distancia parecida.
def resumir_tiempos(datos, origen, destino, distancia):
    minimo, maximo = DISTANCIAS[distancia]
    comparables = (
        datos["origin_borough"].eq(origen)
        & datos["destination_borough"].eq(destino)
        & datos["distance_km"].gt(0)
        & datos["distance_km"].ge(minimo)
        & datos["distance_km"].lt(maximo)
        & duracion_valida(datos)
        & datos["flag_distance"].eq(False)
    )
    # Los registros de bus incluyen otros servicios, como buses escolares.
    # Para la sugerencia usamos los servicios públicos identificados en la encuesta.
    bus_publico = datos["transport_mode_detail"].isin(["local_bus", "express_bus", "select_bus_service"])
    viajes = datos.loc[comparables & (datos["transport_mode"].ne("bus") | bus_publico)].copy()

    # El peso de la encuesta indica cuánto representa cada viaje en la población.
    viajes["minutos_con_peso"] = viajes["travel_time_min"] * viajes["survey_weight"]
    viajes["peso_cuadrado"] = viajes["survey_weight"] ** 2
    resumen = viajes.groupby("transport_mode", as_index=False).agg(
        viajes=("travel_time_min", "size"),
        suma_minutos=("minutos_con_peso", "sum"),
        peso=("survey_weight", "sum"),
        pesos_cuadrados=("peso_cuadrado", "sum"),
        peso_mayor=("survey_weight", "max"),
    )
    resumen["promedio_min"] = resumen["suma_minutos"] / resumen["peso"]
    # Si unos pocos viajes tienen casi todo el peso, la muestra aporta menos de lo que parece.
    resumen["viajes_efectivos"] = resumen["peso"] ** 2 / resumen["pesos_cuadrados"]
    resumen["peso_individual"] = resumen["peso_mayor"] / resumen["peso"]
    resumen["muestra_suficiente"] = (
        resumen["viajes"].ge(MIN_VIAJES)
        & resumen["viajes_efectivos"].ge(MIN_VIAJES_EFECTIVOS)
        & resumen["peso_individual"].le(MAX_PESO_INDIVIDUAL)
    )
    # Si quitar un solo viaje cambia el orden, la sugerencia es sensible a esa observación.
    totales = resumen.set_index("transport_mode")
    peso_restante = viajes["transport_mode"].map(totales["peso"]) - viajes["survey_weight"]
    minutos_restantes = viajes["transport_mode"].map(totales["suma_minutos"]) - viajes["minutos_con_peso"]
    viajes["promedio_sin_un_viaje"] = minutos_restantes / peso_restante.where(peso_restante.gt(0))
    limites = viajes.groupby("transport_mode")["promedio_sin_un_viaje"].agg(["min", "max"])
    resumen["min_sin_un_viaje"] = resumen["transport_mode"].map(limites["min"])
    resumen["max_sin_un_viaje"] = resumen["transport_mode"].map(limites["max"])
    return resumen.sort_values("promedio_min")
