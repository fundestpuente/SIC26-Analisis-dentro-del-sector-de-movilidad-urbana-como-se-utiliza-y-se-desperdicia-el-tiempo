# Prepara un perfil de 2024 por fuente, día, hora y distrito para el panel.
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from backend.analizar_buses import SALIDA, TRAMO
from backend.comparar_movilidad import DISTRITOS, ENCUESTA, cargar_encuesta, duracion_valida

PROCESADOS = ENCUESTA.parent
ARCHIVO_CRUCE = PROCESADOS / "cruce_fuentes_2024.csv"
BUS = PROCESADOS / "bus_segments.csv"
METRO = PROCESADOS / "metro_entradas_2024.csv"
TRAFICO = PROCESADOS / "traffic_volume_clean.csv"
CLASIFICACION = PROCESADOS / "nyc_vehicle_counts_clean.csv"
FRANJA = ["dia", "hora"]
CIUDAD = "ciudad"
TODOS = "todos"
ANIO = 2024
INDICADORES = {
    "encuesta": ("Encuesta de movilidad", "Minutos por viaje", "viajes encuestados"),
    "bus": ("Autobuses MTA", "Minutos adicionales por recorrido de tramo", "recorridos de tramo"),
    "metro": ("Metro MTA", "Entradas estimadas promedio por hora", "fechas con datos"),
    "trafico": ("Volumen de tráfico", "Vehículos por tramo y hora", "tramos-hora observados"),
    "clasificacion": ("Clasificación vehicular", "Vehículos por tramo y hora", "tramos-hora observados"),
}


def distrito(texto):
    return texto.str.strip().str.lower().str.replace(" ", "_", regex=False)


def agregar(datos, por):
    return datos.groupby(por, as_index=False)[["suma", "base", "observaciones"]].sum()


def resumir(datos, fuente):
    # El total de la ciudad se calcula desde los datos, incluso si falta el distrito.
    ciudad = agregar(datos, FRANJA + ["medio"]).assign(distrito=CIUDAD)
    ubicados = datos.loc[datos["distrito"].isin(DISTRITOS)]
    distritos = agregar(ubicados, FRANJA + ["medio", "distrito"])
    return pd.concat([ciudad, distritos], ignore_index=True).assign(fuente=fuente)


def preparar_encuesta():
    datos, faltantes = cargar_encuesta(ENCUESTA)
    if faltantes:
        print("Faltan columnas en la encuesta:", ", ".join(faltantes))
        return pd.DataFrame()
    validos = (
        datos["year"].eq(ANIO) & duracion_valida(datos)
        & datos["day_of_week"].isin(range(1, 8)) & datos["hour"].isin(range(24))
    )
    datos = datos.loc[validos].rename(columns={
        "day_of_week": "dia", "hour": "hora", "origin_borough": "distrito",
        "transport_mode": "medio", "survey_weight": "base",
    })
    datos["suma"] = datos["travel_time_min"] * datos["base"]
    datos["observaciones"] = 1
    return resumir(pd.concat([datos, datos.assign(medio=TODOS)]), "encuesta")


def preparar_bus():
    catalogo = pd.read_csv(SALIDA / "tramos.csv", usecols=TRAMO + ["tramo", "route_id"])
    partes = []
    # El catálogo de rutas no guarda el distrito. Lo recuperamos usando el mismo tramo.
    for bloque in pd.read_csv(BUS, usecols=TRAMO + ["borough", "year"], chunksize=500_000):
        partes.append(bloque.loc[bloque["year"].eq(ANIO), TRAMO + ["borough"]].drop_duplicates())
    ubicaciones = pd.concat(partes).drop_duplicates()
    ubicaciones = ubicaciones.dropna(subset=["borough"]).drop_duplicates(TRAMO, keep=False)
    catalogo = catalogo.merge(ubicaciones.rename(columns={"borough": "distrito"}), on=TRAMO, how="left")

    partes = []
    columnas = ["tramo", "periodo", "day_of_week", "hour", "trip_count", "minutos_adicionales"]
    for ruta, tramos in catalogo.groupby("route_id"):
        datos = pd.read_csv(SALIDA / f"{ruta}.csv", usecols=columnas)
        datos = datos.loc[datos["periodo"].floordiv(100).eq(ANIO)].merge(
            tramos[["tramo", "distrito"]], on="tramo"
        )
        datos = datos.rename(columns={
            "day_of_week": "dia", "hour": "hora", "trip_count": "base", "minutos_adicionales": "suma",
        })
        datos["observaciones"] = datos["base"]
        partes.append(resumir(datos.assign(medio=TODOS), "bus"))
    return agregar(pd.concat(partes), FRANJA + ["medio", "distrito", "fuente"])


def preparar_metro():
    # La descarga oficial ya suma las entradas por distrito en cada fecha y hora.
    por_hora = pd.read_csv(METRO).rename(columns={"ridership": "suma"})
    por_hora["distrito"] = distrito(por_hora["borough"])
    por_hora["fecha"] = pd.to_datetime(por_hora["transit_timestamp"], format="%Y-%m-%d %H:%M:%S",
                                      errors="coerce")
    # Sumamos los distritos antes de contar cada fecha-hora una sola vez para la ciudad.
    ciudad = por_hora.groupby("fecha", as_index=False)["suma"].sum().assign(distrito=CIUDAD)
    datos = pd.concat([ciudad, por_hora[["fecha", "distrito", "suma"]]], ignore_index=True)
    datos["dia"] = datos["fecha"].dt.day_of_week + 1
    datos["hora"] = datos["fecha"].dt.hour
    return agregar(datos.assign(base=1, observaciones=1, medio=TODOS, fuente="metro"),
                   FRANJA + ["medio", "distrito", "fuente"])


# Estas columnas identifican físicamente un tramo en los dos archivos viales.
VIA = ["SegmentID", "via", "extremo_a", "extremo_b", "Direction"]
HORA_VIAL = VIA + ["fecha", "hora"]
ABREVIATURAS = {"AV": "AVENUE", "AVE": "AVENUE", "ST": "STREET", "RD": "ROAD", "BLVD": "BOULEVARD",
                "PL": "PLACE", "DR": "DRIVE", "PKWY": "PARKWAY", "EXPWY": "EXPRESSWAY"}


def identificar_vias(datos):
    for columna in ["via", "desde", "hasta"]:
        texto = datos[columna].str.upper().str.replace(r"[^A-Z0-9]+", " ", regex=True).str.strip()
        # Unificamos abreviaturas al final del nombre, como «34 AV» y «34 AVENUE».
        for abreviatura, nombre in ABREVIATURAS.items():
            texto = texto.str.replace(rf"\b{abreviatura}$", nombre, regex=True)
        datos[columna] = texto.replace("", pd.NA)
    orden = datos["desde"].le(datos["hasta"])
    datos["extremo_a"] = datos["desde"].where(orden, datos["hasta"])
    datos["extremo_b"] = datos["hasta"].where(orden, datos["desde"])
    datos.loc[datos[["desde", "hasta"]].isna().any(axis=1), ["extremo_a", "extremo_b"]] = pd.NA
    datos["Direction"] = datos["Direction"].str.strip().str.upper()
    return datos


def preparar_trafico():
    columnas = ["SegmentID", "street", "fromSt", "toSt", "Direction", "Boro", "DateTime",
                "MM", "Vol", "RequestID", "ValidFor15MinAnalysis"]
    datos = pd.read_csv(TRAFICO, usecols=columnas).rename(
        columns={"street": "via", "fromSt": "desde", "toSt": "hasta"}
    )
    datos = identificar_vias(datos)
    datos["distrito"] = distrito(datos["Boro"])
    mapa = datos[VIA + ["distrito"]].dropna().drop_duplicates()
    # Si las fuentes identifican más de un distrito para el mismo tramo, evitamos asignarlo.
    mapa = mapa.drop_duplicates(VIA, keep=False)
    validos = datos["ValidFor15MinAnalysis"].eq(True) & datos["DateTime"].str.startswith(str(ANIO), na=False)
    datos = datos.loc[validos & datos["Vol"].ge(0) & datos["Vol"].lt(float("inf"))].copy()
    fecha = pd.to_datetime(datos["DateTime"], errors="coerce")
    datos["fecha"] = fecha.dt.normalize()
    datos["hora"] = fecha.dt.hour
    # Cada medición cubre 15 minutos. Una hora requiere sus cuatro cuartos de la misma petición.
    peticiones = datos.groupby(HORA_VIAL + ["distrito", "RequestID"], dropna=False, as_index=False).agg(
        cuartos=("MM", "nunique"), registros=("MM", "size"), volumen=("Vol", "sum")
    )
    completas = peticiones.loc[peticiones["cuartos"].eq(4) & peticiones["registros"].eq(4)]
    # Si se midió dos veces el mismo tramo-hora, promediamos para contarlo una sola vez.
    horas = completas.groupby(HORA_VIAL + ["distrito"], dropna=False, as_index=False)["volumen"].mean()
    return resumir_horas_viales(horas.assign(medio=TODOS), "trafico"), mapa


def resumir_horas_viales(datos, fuente):
    datos = datos.rename(columns={"volumen": "suma"})
    datos["dia"] = datos["fecha"].dt.day_of_week + 1
    return resumir(datos.assign(base=1, observaciones=1), fuente)


def preparar_clasificacion(mapa):
    datos = pd.read_csv(CLASIFICACION, parse_dates=["Date"]).rename(columns={
        "Roadway Name": "via", "From": "desde", "To": "hasta",
        "Date": "fecha", "Hour": "hora", "Veh Class Type": "medio", "Vehicle_Count": "volumen",
    })
    validos = datos["fecha"].dt.year.eq(ANIO) & datos["hora"].isin(range(24)) & datos["volumen"].ge(0)
    datos = identificar_vias(datos.loc[validos].copy())
    # Emparejamos código, vía, extremos y sentido antes de tomar el distrito de tráfico.
    datos = datos.merge(mapa, on=VIA, how="left")
    grupos = HORA_VIAL + ["distrito"]
    clases = datos.groupby(grupos + ["medio"], as_index=False, dropna=False)["volumen"].sum()
    horas = clases.groupby(grupos, as_index=False, dropna=False)["volumen"].sum().assign(medio=TODOS)
    return resumir_horas_viales(pd.concat([horas, clases]), "clasificacion")


def tabla_de_franja(datos, dia, hora, zona):
    # El notebook y el panel muestran el mismo indicador y la misma cobertura.
    franja = datos.loc[
        datos["dia"].eq(dia) & datos["hora"].eq(hora)
        & datos["distrito"].eq(zona) & datos["medio"].eq(TODOS)
    ].set_index("fuente")
    filas = []
    for fuente, (nombre, unidad, muestra) in INDICADORES.items():
        resultado, cobertura = None, "Sin datos"
        if fuente in franja.index:
            fila = franja.loc[fuente]
            resultado = fila["suma"] / fila["base"]
            cantidad = f"{int(fila['observaciones']):,}".replace(",", ".")
            cobertura = f"{cantidad} {muestra}"
        filas.append({"Fuente": nombre, "Indicador": unidad,
                      "Resultado": resultado, "Cobertura": cobertura})
    return pd.DataFrame(filas)


def preparar_cruce():
    entradas = [ENCUESTA, BUS, METRO, TRAFICO, CLASIFICACION, SALIDA / "tramos.csv"]
    faltantes = [str(archivo) for archivo in entradas if not archivo.is_file()]
    if faltantes:
        print("Faltan archivos:\n" + "\n".join(faltantes))
        if not METRO.is_file():
            print("Para preparar el metro, ejecuta python src/scripts/normalize_metro_2024.py.")
        return False
    rutas = pd.read_csv(SALIDA / "tramos.csv", usecols=["route_id"])["route_id"].unique()
    if any(not (SALIDA / f"{ruta}.csv").is_file() for ruta in rutas):
        print("Faltan perfiles de autobús. Ejecuta primero python backend/analizar_buses.py.")
        return False
    bloques = []
    for nombre, calcular in [("Encuesta", preparar_encuesta), ("Autobuses", preparar_bus),
                             ("Metro", preparar_metro)]:
        print(f"Preparando {nombre}...", flush=True)
        bloques.append(calcular())
    print("Preparando volumen y clasificación vehicular...", flush=True)
    trafico, mapa = preparar_trafico()
    bloques.extend([trafico, preparar_clasificacion(mapa)])
    if any(tabla.empty for tabla in bloques):
        print(f"Alguna fuente no tiene datos para {ANIO}. Revisa sus archivos de entrada.")
        return False
    resultado = pd.concat(bloques, ignore_index=True)
    claves = ["fuente", "medio", "distrito", "dia", "hora"]
    resultado = resultado[claves + ["suma", "base", "observaciones"]]
    # Cada fila tiene una sola combinación de filtros y una base mayor a cero.
    if (resultado.isna().any().any() or resultado.duplicated(claves).any()
            or not resultado["base"].gt(0).all() or not resultado["suma"].lt(float("inf")).all()):
        print("El cruce contiene franjas repetidas o valores inválidos. Se conserva el resumen anterior.")
        return False
    # Escribimos primero un archivo temporal para que el panel siempre lea un CSV completo.
    with TemporaryDirectory(dir=PROCESADOS) as temporal:
        archivo = Path(temporal) / ARCHIVO_CRUCE.name
        resultado.to_csv(archivo, index=False)
        archivo.replace(ARCHIVO_CRUCE)
    print(f"Guardadas {len(resultado):,} franjas en {ARCHIVO_CRUCE}.")
    return True


if __name__ == "__main__":
    if not preparar_cruce():
        quit(1)
