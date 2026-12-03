# Pantalla para explorar la actividad y comparar tiempos de viaje.

import json

import streamlit as st

from backend.comparar_movilidad import (
    DISTANCIAS,
    DISTRITOS,
    ENCUESTA,
    MAPA_DISTRITOS,
    MIN_VIAJES,
    MIN_VIAJES_EFECTIVOS,
    MAX_PESO_INDIVIDUAL,
    MODOS,
    cargar_encuesta,
    resumir_actividad,
    resumir_duraciones,
    resumir_origenes,
    resumir_tiempos,
)


DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


# Volvemos a leer el archivo cuando cambia.
@st.cache_data(max_entries=2, show_spinner=False)
def leer_encuesta(archivo, fecha_archivo):
    return cargar_encuesta(archivo)


@st.cache_data(show_spinner=False)
def leer_distritos():
    return json.loads(MAPA_DISTRITOS.read_text(encoding="utf-8"))["features"]


def elegir_medio(datos, clave):
    presentes = datos["transport_mode"].unique()
    opciones = ["Todos"] + [medio for medio in MODOS if medio in presentes]
    medio = st.selectbox("Vehículo o medio de transporte", opciones,
                         format_func=lambda valor: MODOS.get(valor, valor), key=clave)
    if medio == "Todos":
        return datos
    return datos.loc[datos["transport_mode"].eq(medio)]


def mostrar_mapa_actividad(franja):
    resumen = resumir_origenes(franja)
    if resumen.empty:
        st.info("La encuesta no registró viajes con origen conocido para este filtro.")
        return

    st.caption("Porcentaje estimado de los viajes encuestados que parten de cada distrito en la franja elegida.")
    mapa, detalle = st.columns([1.7, 1])
    with mapa:
        if MAPA_DISTRITOS.is_file():
            porcentajes = resumen.set_index("origin_borough")["proporcion"].to_dict()
            registros = resumen.set_index("origin_borough")["viajes"].to_dict()
            formas = []
            # Los límites salen del mapa oficial. La encuesta aporta el color de cada distrito.
            for forma in leer_distritos():
                nombre = forma["properties"]["boroname"]
                distrito = nombre.lower().replace(" ", "_")
                formas.append({
                    "type": "Feature",
                    "geometry": forma["geometry"],
                    "properties": {
                        "distrito": nombre,
                        "participacion": porcentajes.get(distrito),
                        "viajes": int(registros.get(distrito, 0)),
                    },
                })
            st.vega_lite_chart(spec={
                "data": {"values": formas},
                "height": 355,
                "projection": {"type": "mercator"},
                "mark": {"type": "geoshape", "stroke": "#9099a4", "strokeWidth": 1},
                "encoding": {
                    "color": {
                        "condition": {
                            "test": "isValid(datum.properties.participacion)",
                            "field": "properties.participacion", "type": "quantitative",
                            "scale": {"domain": [0, 1], "scheme": "blues"},
                            "legend": {"title": "Proporción de viajes", "format": ".0%"},
                        },
                        "value": "#c9cdd2",
                    },
                    "tooltip": [
                        {"field": "properties.distrito", "title": "Distrito"},
                        {"field": "properties.participacion", "title": "Proporción",
                         "type": "quantitative", "format": ".1%"},
                        {"field": "properties.viajes", "title": "Viajes observados"},
                    ],
                },
            }, alt="Mapa de los distritos de Nueva York por proporción estimada de viajes.")
        else:
            st.info("No se encontró el mapa de distritos.")
    with detalle, st.container(border=True):
        tabla = resumen.sort_values("proporcion", ascending=False).copy()
        tabla["Distrito"] = tabla["origin_borough"].map(DISTRITOS)
        tabla["Proporción (%)"] = (100 * tabla["proporcion"]).round(1)
        tabla["Viajes observados"] = tabla["viajes"]
        st.dataframe(tabla[["Distrito", "Proporción (%)", "Viajes observados"]], hide_index=True,
                     alt="Distribución estimada de viajes y tamaño de muestra por distrito.")
        st.caption("Gris significa que la encuesta no observó viajes del grupo en ese distrito.")


def mostrar_recomendacion(franja):
    st.subheader("Qué medio podría tardar menos")
    opciones = list(DISTRITOS)
    izquierda, centro, derecha = st.columns(3)
    origen = izquierda.selectbox("Distrito de origen", opciones, index=2,
                                 format_func=DISTRITOS.get, key="mov_origen")
    destino = centro.selectbox("Distrito de destino", opciones, index=2,
                               format_func=DISTRITOS.get, key="mov_destino")
    distancia = derecha.selectbox("Distancia aproximada", list(DISTANCIAS), index=1, key="mov_distancia")
    resumen = resumir_tiempos(franja, origen, destino, distancia)
    if resumen.empty:
        st.info("No hay viajes comparables para estos filtros. No hay base para sugerir un medio.")
        return

    # Con una muestra pequeña mostramos lo observado como posibilidad.
    # Para sugerir un medio necesitamos dos opciones con muestras suficientes y pesos repartidos.
    resumen["Medio"] = resumen["transport_mode"].map(MODOS)
    resumen["Viajes observados"] = resumen["viajes"]
    resumen["Tiempo promedio (min)"] = resumen["promedio_min"].round(2)
    resumen["Muestra efectiva"] = resumen["viajes_efectivos"].round(1)
    resumen["Mayor peso (%)"] = (100 * resumen["peso_individual"]).round(1)
    respaldados = resumen.loc[resumen["muestra_suficiente"]]
    if len(respaldados) < 2:
        if respaldados.empty:
            posible = resumen.iloc[0]
        else:
            posible = respaldados.iloc[0]
        st.info(f"Posible opción histórica: {posible['Medio']} ({posible['viajes']} viajes observados). "
                "Falta evidencia para recomendar un medio.")
    else:
        mostrar_indicadores(resumen, respaldados)

    st.dataframe(resumen[["Medio", "Tiempo promedio (min)", "Viajes observados",
                         "Muestra efectiva", "Mayor peso (%)"]], hide_index=True,
                 alt="Tiempos ponderados y cobertura de cada medio.")
    st.caption(f"Para sugerir un medio, dos opciones deben alcanzar {MIN_VIAJES} viajes observados, "
               f"{MIN_VIAJES_EFECTIVOS} efectivos según sus pesos y un máximo de "
               f"{MAX_PESO_INDIVIDUAL:.0%} del peso en un viaje individual. "
               "La muestra efectiva disminuye cuando pocos viajes concentran mucho peso. "
               "Se usan duraciones menores a 24 horas. La opción más rápida debe seguir siéndolo "
               "al comprobar cuánto afectan los viajes individuales.")


# Comparamos la opción más rápida con la más lenta que tenga datos o con la que sea elegida.
def mostrar_indicadores(resumen, respaldados):
    mejor = respaldados.iloc[0]
    empate = respaldados["promedio_min"].round(2).eq(round(mejor["promedio_min"], 2))
    if empate.sum() > 1:
        nombres = ", ".join(respaldados.loc[empate, "Medio"])
        st.info(f"Tiempos similares según la precisión mostrada: {nombres}.")
    elif mejor["max_sin_un_viaje"] >= respaldados.iloc[1:]["min_sin_un_viaje"].min():
        st.info(f"Posible opción histórica: {mejor['Medio']}. "
                "El orden puede cambiar al quitar un viaje de la muestra.")
    else:
        st.success(f"Medio sugerido: {mejor['Medio']}, entre las opciones con muestra suficiente.")

    resto = resumen.loc[resumen["Medio"].ne(mejor["Medio"])]
    opcion = st.selectbox("Comparar con", ["El más lento con datos suficientes"] + resto["Medio"].tolist(),
                          key="mov_comparar_con")
    if opcion == "El más lento con datos suficientes":
        otro = respaldados.iloc[-1]
    else:
        otro = resto.loc[resto["Medio"].eq(opcion)].iloc[0]
    if not otro["muestra_suficiente"]:
        st.info(f"{otro['Medio']} tiene {otro['viajes']} viajes observados. "
                "La tabla muestra su tiempo, con datos insuficientes para comparar la diferencia.")
        return

    diferencia = otro["Tiempo promedio (min)"] - mejor["Tiempo promedio (min)"]
    izquierda, centro, derecha = st.columns(3)
    izquierda.metric(mejor["Medio"], f"{mejor['promedio_min']:.2f} min", border=True)
    centro.metric(otro["Medio"], f"{otro['promedio_min']:.2f} min", border=True)
    derecha.metric("Diferencia observada", f"{diferencia:.2f} min", border=True)
    st.caption(f"Viajes observados: {mejor['viajes']} de {mejor['Medio']} y {otro['viajes']} de {otro['Medio']}.")


def mostrar_panorama(datos):
    resumen = resumir_actividad(datos, "transport_mode")
    resumen["Medio"] = resumen["transport_mode"].map(MODOS)
    muestra, medios, distritos = st.columns(3)
    muestra.metric("Viajes observados", f"{len(datos):,}", border=True)
    medios.metric("Medios en la encuesta", len(resumen), border=True)
    distritos.metric("Distritos de origen", datos.loc[datos["origin_borough"].isin(DISTRITOS),
                                                    "origin_borough"].nunique(), border=True)
    with st.container(border=True):
        st.subheader("Cómo se mueve la ciudad")
        st.bar_chart(resumen, x="Medio", y="porcentaje", y_label="Porcentaje estimado de viajes",
                     horizontal=True, sort="-porcentaje", height=370,
                     alt="Participación de cada medio en la encuesta de movilidad.")
        st.caption("Participación estimada con los pesos de la encuesta.")


# Ambas vistas semanales usan el mismo vehículo y muestran el tamaño de la muestra.
def mostrar_semana(datos):
    with st.container(border=True):
        filtro, indicador = st.columns(2)
        with filtro:
            datos = elegir_medio(datos, "medio_semana")
        with indicador:
            medida = st.segmented_control("Indicador", ["Actividad", "Duración observada"],
                                          default="Actividad", key="indicador_semana")

    datos = datos.loc[datos["day_of_week"].isin(range(1, 8)) & datos["hour"].isin(range(24))]
    if medida == "Duración observada":
        por_dia = resumir_duraciones(datos, "day_of_week")
        franjas = resumir_duraciones(datos, ["day_of_week", "hour"])
        por_dia = por_dia.loc[por_dia["viajes"].ge(MIN_VIAJES)].copy()
        franjas = franjas.loc[franjas["viajes"].ge(MIN_VIAJES)].copy()
        valor, unidad = "promedio_min", "Duración promedio (min)"
        st.caption(f"Los tiempos muestran la duración completa del viaje, que también depende de la distancia. "
                   f"Cada resultado requiere al menos {MIN_VIAJES} viajes observados de menos de 24 horas.")
    else:
        por_dia = resumir_actividad(datos, "day_of_week")
        franjas = resumir_actividad(datos, ["day_of_week", "hour"])
        valor, unidad = "porcentaje", "Porcentaje estimado de viajes"
        st.caption("Los porcentajes muestran qué parte de los viajes de la semana corresponde a cada día y hora.")

    if por_dia.empty:
        st.info("La encuesta tiene pocos viajes para mostrar este indicador del medio elegido.")
        return

    for tabla in [por_dia, franjas]:
        tabla["Día"] = tabla["day_of_week"].map(dict(enumerate(DIAS, start=1)))
    destacado = por_dia.loc[por_dia[valor].idxmax()]
    st.metric(f"Día con mayor {medida.lower()}", destacado["Día"],
              help=f"{destacado[valor]:.1f} {'%' if valor == 'porcentaje' else 'min'} · "
                   f"{int(destacado['viajes'])} viajes observados", border=True, width="content")

    dias, horas = st.columns([1, 1.7])
    with dias, st.container(border=True):
        st.subheader("Día de la semana")
        st.vega_lite_chart(por_dia, {
            "height": 255,
            "mark": {"type": "bar", "cornerRadiusEnd": 3, "color": "#087F70"},
            "encoding": {
                "y": {"field": "Día", "type": "ordinal", "sort": DIAS, "title": None},
                "x": {"field": valor, "type": "quantitative", "title": unidad},
                "tooltip": [
                    {"field": "Día"},
                    {"field": valor, "title": unidad, "type": "quantitative", "format": ".2f"},
                    {"field": "viajes", "title": "Viajes observados"},
                ],
            },
        }, alt=f"{unidad} por día de la semana para el medio elegido.")
    with horas, st.container(border=True):
        st.subheader("Hora de salida")
        if franjas.empty:
            st.info("La muestra alcanza para el resumen diario. Por hora, la cobertura es insuficiente.")
            return
        franjas["Hora"] = franjas["hour"].map(lambda hora: f"{hora:02d}:00")
        st.vega_lite_chart(franjas, {
            "height": 255,
            "mark": "rect",
            "encoding": {
                "x": {"field": "Hora", "type": "ordinal", "axis": {"labelAngle": -45, "title": None}},
                "y": {"field": "Día", "type": "ordinal", "sort": DIAS, "title": None},
                "color": {"field": valor, "type": "quantitative", "title": unidad,
                          "scale": {"scheme": "teals"}, "legend": {"orient": "bottom"}},
                "tooltip": [
                    {"field": "Día"}, {"field": "Hora"},
                    {"field": valor, "title": unidad, "type": "quantitative", "format": ".2f"},
                    {"field": "viajes", "title": "Viajes observados"},
                ],
            },
        }, alt=f"Mapa de calor de {unidad.lower()} por día y hora.")


def mostrar_movilidad(vista):
    titulos = {"Panorama": "Movilidad en Nueva York", "Semana": "Actividad y tiempos por semana",
               "Mapa": "Mapa de actividad", "Comparar medios": "Comparar medios de transporte"}
    st.title(titulos[vista])
    st.caption("Encuesta de movilidad de Nueva York · 2024")
    if not ENCUESTA.is_file():
        st.info("Coloca mobility_trips.csv en data/processed para consultar la encuesta.")
        return

    datos, faltantes = leer_encuesta(ENCUESTA, ENCUESTA.stat().st_mtime_ns)
    if datos is None:
        st.error("Faltan columnas en la encuesta: " + ", ".join(faltantes))
        return

    if datos.empty:
        st.info("La encuesta no tiene viajes válidos para mostrar.")
        return
    if vista == "Panorama":
        mostrar_panorama(datos)
        return
    if vista == "Semana":
        mostrar_semana(datos)
        return

    with st.container(border=True):
        if vista == "Mapa":
            datos = elegir_medio(datos, "mov_modo_mapa")
        izquierda, derecha = st.columns(2)
        dia = izquierda.selectbox("Día de salida", list(range(1, 8)),
                                  format_func=lambda n: DIAS[n - 1], key="mov_dia")
        hora = derecha.selectbox("Hora de salida", list(range(24)), index=8,
                                 format_func=lambda h: f"{h:02d}:00", key="mov_hora")
        if vista == "Comparar medios":
            ampliar = st.checkbox("Incluir la hora anterior y la siguiente", key="mov_ampliar",
                                  help="Aumenta la muestra usando solo horas del mismo día.")
        else:
            ampliar = False
    desde = max(0, hora - int(ampliar))
    hasta = min(23, hora + int(ampliar))
    franja = datos.loc[datos["day_of_week"].eq(dia) & datos["hour"].between(desde, hasta)]
    if ampliar:
        st.caption(f"Salidas incluidas el {DIAS[dia - 1].lower()}, desde las {desde:02d}:00 "
                   f"hasta las {hasta:02d}:59, hora de Nueva York.")
    if vista == "Mapa":
        mostrar_mapa_actividad(franja)
    else:
        mostrar_recomendacion(franja)
