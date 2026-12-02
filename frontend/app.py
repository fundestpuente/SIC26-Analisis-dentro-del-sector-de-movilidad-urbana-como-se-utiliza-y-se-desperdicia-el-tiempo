# Explora los resultados de autobuses guardados por analizar_buses.py.

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Python necesita la carpeta del proyecto para encontrar backend al arrancar desde frontend.
raiz_proyecto = str(Path(__file__).resolve().parents[1])
if raiz_proyecto not in sys.path:
    sys.path.insert(0, raiz_proyecto)

from backend.analizar_buses import (
    ARCHIVO_RESUMEN,
    COORDENADAS,
    MIN_MESES_COMPARACION,
    MIN_MESES_REFERENCIA,
    MIN_RECORRIDOS,
    PARADAS,
    SALIDA,
    calcular_indicadores,
    comparar_horas,
    franjas_compartidas,
    indicadores_de_un_tramo,
    indicadores_por_grupo,
    indicadores_por_tramo,
    leer_resultado,
    tiempos_de_rutas,
    trayectos_compartidos,
)
from frontend.vista_movilidad import mostrar_movilidad
from frontend.vista_cruce import mostrar_cruce

DIAS = {1: "Lunes", 2: "Martes", 3: "Miércoles", 4: "Jueves",
        5: "Viernes", 6: "Sábado", 7: "Domingo"}
SENTIDOS = {"N": "Norte", "S": "Sur", "E": "Este", "W": "Oeste"}


# La fecha de modificación permite recargar un archivo cuando se vuelve a generar.
@st.cache_data(max_entries=12, show_spinner=False)
def leer_csv(ruta, fecha_de_modificacion):
    return leer_resultado(ruta)


def hora_local(hora):
    return f"{hora:02d}:00"


# Muestra las diferencias por día y hora del tramo seleccionado.
def mostrar_horarios(perfil):
    franjas = indicadores_por_grupo(perfil, ["day_of_week", "hour"])
    franjas["Día"] = franjas["day_of_week"].map(DIAS)
    franjas["Hora"] = franjas["hour"].map(hora_local)

    st.vega_lite_chart(franjas, {
        "mark": "rect",
        "encoding": {
            "x": {"field": "Hora", "type": "ordinal", "axis": {"labelAngle": -45}},
            "y": {"field": "Día", "type": "ordinal", "sort": list(DIAS.values())},
            "color": {"field": "Minutos adicionales", "type": "quantitative",
                      "scale": {"scheme": "oranges"}},
            "tooltip": [
                {"field": "Día"}, {"field": "Hora"},
                {"field": "Minutos adicionales", "type": "quantitative", "format": ".2f"},
                {"field": "trip_count", "type": "quantitative", "title": "Recorridos"},
            ],
        },
    })
    st.caption("Minutos adicionales por recorrido. Una celda vacía indica falta de datos.")


# Compara dos horas usando solo los meses que ambas tienen en común.
def mostrar_comparacion(datos, horas):
    if len(horas) < 2:
        st.info("Este día tiene datos para una sola hora.")
        return

    primera = st.selectbox("Primera hora", horas, format_func=hora_local)
    segunda = st.selectbox("Segunda hora", horas, index=1, format_func=hora_local)
    if primera == segunda:
        st.info("Selecciona dos horas distintas.")
        return

    resultados, meses_comunes = comparar_horas(datos, primera, segunda)
    if resultados is None:
        st.info(f"Estas horas tienen {meses_comunes} meses en común. Se necesitan al menos "
                f"{MIN_MESES_COMPARACION} para compararlas.")
        return

    columna = "Promedio observado (min)"
    tiempos = pd.DataFrame(resultados, columns=[columna, "Recorridos"])
    tiempos.insert(0, "Hora", [hora_local(primera), hora_local(segunda)])
    st.dataframe(tiempos.round(2), hide_index=True)
    diferencia = abs(tiempos[columna].iloc[0] - tiempos[columna].iloc[1])
    if diferencia >= 0.005:
        mas_rapida = tiempos.loc[tiempos[columna].idxmin(), "Hora"]
        st.write(f"En estos meses, el tramo tardó {diferencia:.2f} min menos a las {mas_rapida}.")
    else:
        st.write("Los tiempos coinciden al redondearlos a dos decimales.")
    st.caption(f"{meses_comunes} meses en común. Cada mes pesa igual en la comparación.")


# Sigue una misma hora y día de la semana a lo largo del historial.
def mostrar_tendencia(datos, horas):
    hora = st.selectbox("Hora de la tendencia", horas, format_func=hora_local)
    tendencia = calcular_indicadores(datos.loc[datos["hour"].eq(hora)].copy())
    tendencia["Mes"] = pd.to_datetime(tendencia["periodo"].astype(str), format="%Y%m").dt.strftime("%Y-%m")
    st.line_chart(tendencia.sort_values("Mes"), x="Mes",
                  y=["Promedio observado (min)", "Referencia (min)"])
    st.caption("Cada punto representa un mes con datos suficientes para el día y la hora elegidos.")
    st.dataframe(tendencia[["Mes", "Promedio observado (min)", "Minutos adicionales", "trip_count"]]
                 .rename(columns={"trip_count": "Recorridos"}).sort_values("Mes").round(2), hide_index=True)


# Ordena los tramos de la ruta por sus minutos adicionales por recorrido.
def mostrar_tramos(datos, catalogo):
    totales = indicadores_por_tramo(datos)
    tabla = totales.merge(catalogo[["tramo", "stop_order", "paradas"]], on="tramo")
    tabla = tabla.sort_values("Minutos adicionales", ascending=False)
    tabla = tabla.rename(columns={"stop_order": "Orden", "paradas": "Tramo", "trip_count": "Recorridos"})
    st.dataframe(tabla[["Orden", "Tramo", "Minutos adicionales", "Índice (%)", "Recorridos", "Meses"]]
                 .round(2), hide_index=True)
    st.caption("Cada tramo se compara con su propia referencia. La cobertura puede variar.")


# Dibuja una línea entre las dos paradas de cada tramo.
def mostrar_mapa(datos, catalogo):
    if any(columna not in catalogo for columna in COORDENADAS):
        st.info("Vuelve a generar los resultados para agregar las coordenadas al catálogo de tramos.")
        return

    izquierda, derecha = st.columns(2)
    dia = izquierda.selectbox("Día del mapa", [None] + list(DIAS),
                              format_func=lambda valor: DIAS.get(valor, "Todos los días"))
    hora = derecha.selectbox("Hora del mapa", [None] + list(range(24)),
                             format_func=lambda valor: "Todas las horas" if valor is None else hora_local(valor))
    if dia is not None:
        datos = datos.loc[datos["day_of_week"].eq(dia)]
    if hora is not None:
        datos = datos.loc[datos["hour"].eq(hora)]
    if datos.empty:
        st.info("No hay datos suficientes para este día y hora.")
        return

    tiempos = indicadores_por_tramo(datos)
    mapa = tiempos.merge(catalogo[["tramo", "paradas"] + COORDENADAS], on="tramo")
    sin_coordenadas = mapa[COORDENADAS].isna().any(axis=1)
    mapa = mapa.loc[~sin_coordenadas]
    if mapa.empty:
        st.info("Los tramos de esta franja no tienen las coordenadas necesarias para el mapa.")
        return

    # Los colores muestran minutos adicionales por recorrido. Al pasar el cursor por una línea se ven las paradas y los datos de cada calculo
    st.vega_lite_chart(mapa, {
        "height": 400,
        "projection": {"type": "mercator"},
        "mark": {"type": "rule", "strokeWidth": 6, "strokeCap": "round"},
        "encoding": {
            "longitude": {"field": "from_longitude", "type": "quantitative"},
            "latitude": {"field": "from_latitude", "type": "quantitative"},
            "longitude2": {"field": "to_longitude"},
            "latitude2": {"field": "to_latitude"},
            "color": {"field": "Minutos adicionales", "type": "quantitative",
                      "scale": {"scheme": "yelloworangered", "domainMin": 0},
                      "title": "Minutos adicionales por recorrido"},
            "tooltip": [
                {"field": "paradas", "title": "Tramo"},
                {"field": "Promedio observado (min)", "type": "quantitative", "format": ".2f"},
                {"field": "Minutos adicionales", "type": "quantitative", "format": ".2f"},
                {"field": "trip_count", "type": "quantitative", "title": "Recorridos"},
                {"field": "Meses", "type": "quantitative"},
            ],
        },
    })
    st.caption(f"Se muestran {len(mapa)} de {len(catalogo)} tramos comparables del sentido y servicio. "
               "Las líneas unen paradas en forma directa y sirven para ubicar los tramos.")
    if sin_coordenadas.any():
        st.caption(f"Tramos de la franja sin coordenadas completas: {sin_coordenadas.sum()}.")


# Compara dos rutas entre las mismas paradas, en el mismo orden.
def mostrar_comparacion_rutas(catalogo):
    columnas_necesarias = PARADAS + ["distance_km"]
    if any(columna not in catalogo for columna in columnas_necesarias):
        st.info("Vuelve a generar los resultados para preparar el comparador de rutas.")
        return

    compartidos = trayectos_compartidos(catalogo)
    if compartidos.empty:
        st.info("No hay dos rutas comparables entre las mismas paradas.")
        return

    pares = compartidos.drop_duplicates(PARADAS).copy()
    origen = pares["from_stop_name"].fillna(pares["from_stop_id"])
    destino = pares["to_stop_name"].fillna(pares["to_stop_id"])
    pares["nombre"] = origen + " → " + destino
    # Si dos pares se llaman igual, sus códigos permiten distinguirlos al elegir.
    mismo_nombre = pares["nombre"].duplicated(keep=False)
    pares.loc[mismo_nombre, "nombre"] += (
        " (" + pares.loc[mismo_nombre, "from_stop_id"]
        + " → " + pares.loc[mismo_nombre, "to_stop_id"] + ")"
    )
    pares = pares.sort_values("nombre")
    st.caption("Usa los filtros de esta pestaña para elegir el trayecto y los dos servicios.")
    elegido = st.selectbox("Paradas del trayecto", pares.index.tolist(),
                           format_func=pares["nombre"].get)
    par = pares.loc[elegido]
    opciones = compartidos.loc[
        compartidos["from_stop_id"].eq(par["from_stop_id"])
        & compartidos["to_stop_id"].eq(par["to_stop_id"])
    ].copy()
    opciones["nombre"] = (
        opciones["route_id"] + " · " + opciones["route_type"] + " · "
        + opciones["direction"].map(SENTIDOS).fillna(opciones["direction"])
        + " · tramo " + opciones["stop_order"].astype(str)
    )
    izquierda, derecha = st.columns(2)
    primera = izquierda.selectbox("Primera ruta", opciones.index.tolist(),
                                    format_func=opciones["nombre"].get)
    ruta_a = opciones.loc[primera]
    otras = opciones.index[opciones["route_id"].ne(ruta_a["route_id"])]
    segunda = derecha.selectbox("Segunda ruta", otras.tolist(),
                                 format_func=opciones["nombre"].get)
    ruta_b = opciones.loc[segunda]

    perfiles = []
    for opcion in [ruta_a, ruta_b]:
        archivo = SALIDA / f"{opcion['route_id']}.csv"
        if not archivo.is_file():
            st.info("Falta el archivo de una de las rutas. Vuelve a generar los resultados.")
            return
        datos = leer_csv(archivo, archivo.stat().st_mtime_ns)
        perfiles.append(datos.loc[datos["tramo"].eq(opcion["tramo"])])

    a, b = perfiles
    comunes = franjas_compartidas(a, b)
    if comunes.empty:
        st.info(f"Estas opciones necesitan al menos {MIN_MESES_COMPARACION} meses en común "
                "para un mismo día y hora.")
        return

    dias = sorted(comunes["day_of_week"].unique())
    dia = st.selectbox("Día para comparar rutas", dias, format_func=DIAS.get)
    comunes = comunes.loc[comunes["day_of_week"].eq(dia)]
    hora = st.selectbox("Hora para comparar rutas", sorted(comunes["hour"].unique()),
                        format_func=hora_local)
    comunes = comunes.loc[comunes["hour"].eq(hora)]

    tiempo_a, tiempo_b = tiempos_de_rutas(comunes)
    tabla = pd.DataFrame({
        "Servicio": [ruta_a["nombre"], ruta_b["nombre"]],
        "Distancia (km)": [ruta_a["distance_km"], ruta_b["distance_km"]],
        "Tiempo promedio a bordo (min)": [tiempo_a, tiempo_b],
        "Recorridos": [comunes["trip_count_a"].sum(), comunes["trip_count_b"].sum()],
    })
    st.dataframe(tabla.round({"Distancia (km)": 3, "Tiempo promedio a bordo (min)": 2}), hide_index=True)
    diferencia = abs(tiempo_a - tiempo_b)
    if diferencia >= 0.005:
        mas_rapida = ruta_a if tiempo_a < tiempo_b else ruta_b
        st.write(f"En estos meses, el servicio {mas_rapida['route_id']} "
                 f"({mas_rapida['route_type']}) tardó {diferencia:.2f} min menos en el tramo.")
    else:
        st.write("La diferencia de tiempo fue menor a 0,01 min.")
    st.caption(f"{comunes['periodo'].nunique()} meses en común, con el mismo peso. "
               "El tiempo a bordo excluye la espera y los transbordos.")


# Muestra la lista de rutas sin cargar los archivos de cada una.
def mostrar_resumen_general():
    archivo = SALIDA / ARCHIVO_RESUMEN
    if not archivo.is_file():
        st.info("Genera el resumen con `python backend/analizar_buses.py`.")
        return

    resumen = leer_csv(archivo, archivo.stat().st_mtime_ns)
    st.caption(f"{len(resumen)} rutas con datos. Pulsa el nombre de una columna para ordenar la tabla.")
    columnas = {
        "route_id": "Ruta",
        "minutos_por_recorrido": "Minutos adicionales por recorrido de tramo",
        "recorridos": "Recorridos de tramo",
        "tramos": "Tramos incluidos",
        "meses": "Meses con datos",
    }
    tabla = resumen[list(columnas)].rename(columns=columnas)
    st.dataframe(
        tabla,
        hide_index=True,
        column_config={columnas["minutos_por_recorrido"]: st.column_config.NumberColumn(format="%.2f")},
    )
    st.caption("Cada ruta se resume con los tramos y franjas que tienen datos suficientes. Un mismo "
               "autobús puede contar en varios tramos. La cifra describe minutos adicionales por "
               "recorrido de tramo y puede variar según los tramos incluidos.")


def mostrar_app():
    st.set_page_config(page_title="El costo invisible del tráfico", page_icon=":material/traffic:", layout="wide")

    with st.sidebar:
        st.markdown("**El costo invisible del tráfico**")
        vista = st.radio(
            "Explorar movilidad",
            ["Panorama", "Semana", "Mapa", "Comparar medios", "Rutas de autobús"],
            key="vista",
        )
        st.caption("Nueva York")

    if vista in ["Semana", "Mapa"]:
        contenido = st.segmented_control(
            "Datos para explorar", ["Cinco fuentes", "Encuesta de movilidad"],
            default="Cinco fuentes", key=f"datos_{vista}",
        )
        if contenido != "Encuesta de movilidad":
            st.title("Semana de movilidad" if vista == "Semana" else "Mapa de movilidad")
            mostrar_cruce(vista)
            return

    if vista != "Rutas de autobús":
        mostrar_movilidad(vista)
        return

    st.title("Rutas de autobús")
    st.caption("Autobuses de Nueva York · 2023–2024")
    with st.expander("Minutos adicionales por ruta"):
        mostrar_resumen_general()

    archivo = SALIDA / "tramos.csv"
    if not archivo.is_file():
        st.info("Primero genera los resultados con `python backend/analizar_buses.py`.")
        return

    catalogo_completo = leer_csv(archivo, archivo.stat().st_mtime_ns)
    if catalogo_completo.empty:
        st.info("El catálogo no tiene tramos disponibles. Revisa el CSV y regenera los resultados.")
        return
    izquierda, centro, derecha = st.columns(3)
    ruta = izquierda.selectbox("Ruta", sorted(catalogo_completo["route_id"].unique()))
    catalogo = catalogo_completo.loc[catalogo_completo["route_id"].eq(ruta)].copy()
    sentido = centro.selectbox("Sentido", sorted(catalogo["direction"].unique()),
                               format_func=lambda codigo: SENTIDOS.get(codigo, codigo))
    catalogo = catalogo.loc[catalogo["direction"].eq(sentido)]
    servicio = derecha.selectbox("Tipo de servicio", sorted(catalogo["route_type"].unique()))
    catalogo = catalogo.loc[catalogo["route_type"].eq(servicio)].copy()

    # Si falta un nombre, mostramos el código de la parada que ya trae el CSV.
    paradas = catalogo["segment_id"].str.split("|", regex=False)
    origen = catalogo["from_stop_name"].fillna(paradas.str[2])
    destino = catalogo["to_stop_name"].fillna(paradas.str[3])
    catalogo["paradas"] = origen + " → " + destino
    catalogo["opcion"] = catalogo["stop_order"].astype(str) + ". " + catalogo["paradas"]
    etiquetas = catalogo.set_index("tramo")["opcion"].to_dict()
    tramo = st.selectbox("Tramo", catalogo["tramo"].tolist(), format_func=etiquetas.get)

    archivo_ruta = SALIDA / f"{ruta}.csv"
    if not archivo_ruta.is_file():
        st.info("Falta el archivo de esta ruta. Vuelve a generar los resultados de autobuses.")
        return

    datos = leer_csv(archivo_ruta, archivo_ruta.stat().st_mtime_ns)
    datos_ruta = datos.loc[datos["tramo"].isin(catalogo["tramo"])]
    perfil = datos_ruta.loc[datos_ruta["tramo"].eq(tramo)]
    if perfil.empty:
        st.info("Este tramo no tiene un perfil disponible.")
        return

    # Mostramos los promedios del tramo elegido junto con la cobertura.
    resumen = indicadores_de_un_tramo(perfil)
    tarjetas = st.columns(4)
    tarjetas[0].metric("Tiempo promedio", f"{resumen['Promedio observado (min)']:.2f} min")
    tarjetas[1].metric("Referencia histórica", f"{resumen['Referencia (min)']:.2f} min")
    tarjetas[2].metric("Minutos adicionales por recorrido", f"{resumen['Minutos adicionales']:.2f} min")
    tarjetas[3].metric("Índice de Tiempo Perdido", f"{resumen['Índice (%)']:.1f} %")
    st.caption(f"{perfil['periodo'].nunique()} meses · {int(resumen['trip_count']):,} recorridos del tramo")

    horarios, comparador, tendencia, tramos, mapa, rutas = st.tabs(
        ["Horarios", "Comparar horas", "Tendencia mensual", "Tramos de la ruta", "Mapa", "Comparar rutas"]
    )
    with horarios:
        mostrar_horarios(perfil)
    with comparador:
        dias = sorted(perfil["day_of_week"].unique())
        dia = st.selectbox("Día de la semana", dias, format_func=DIAS.get)
        datos_dia = perfil.loc[perfil["day_of_week"].eq(dia)]
        mostrar_comparacion(datos_dia, sorted(datos_dia["hour"].unique()))
    with tendencia:
        dia = st.selectbox("Día de la tendencia", dias, format_func=DIAS.get)
        datos_dia = perfil.loc[perfil["day_of_week"].eq(dia)]
        mostrar_tendencia(datos_dia, sorted(datos_dia["hour"].unique()))
    with tramos:
        mostrar_tramos(datos_ruta, catalogo)
    with mapa:
        mostrar_mapa(datos_ruta, catalogo)
    with rutas:
        mostrar_comparacion_rutas(catalogo_completo)
    with st.expander("Cómo se calcula"):
        st.write(f"La referencia es el percentil 25 de los promedios del mismo tramo, servicio y orden, "
                 f"con al menos {MIN_MESES_REFERENCIA} meses y {MIN_RECORRIDOS} recorridos por franja mensual. "
                 "Los grupos con distancias ambiguas quedan fuera de la comparación.")
        st.write("El índice divide los minutos adicionales por los minutos de referencia. "
                 "Una diferencia pequeña puede dar un porcentaje alto cuando la referencia es corta. "
                 "Estos resultados describen tiempos históricos de autobuses entre paradas de referencia.")


mostrar_app()
