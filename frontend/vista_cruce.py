# Muestra los indicadores de las cinco fuentes con los mismos filtros.
import pandas as pd
import streamlit as st

from backend.comparar_movilidad import DISTRITOS, MODOS
from backend.cruzar_fuentes import ANIO, ARCHIVO_CRUCE, CIUDAD, INDICADORES, TODOS
from frontend.vista_movilidad import DIAS, MAPA_DISTRITOS, leer_distritos

CLASES = {
    "Autos": "Autos particulares", "Taxis": "Taxis",
    "Commercial Vehicle": "Vehículos comerciales", "Heavy Truck": "Camiones pesados",
    "Medium Truck": "Camiones medianos", "School Bus": "Autobuses escolares",
    "Other Bus": "Otros autobuses", "Other/General Trucks": "Otros camiones",
}


@st.cache_data(max_entries=2, show_spinner=False)
def cargar_cruce(archivo, modificacion):
    datos = pd.read_csv(archivo)
    datos["valor"] = datos["suma"] / datos["base"]
    return datos


def mostrar_frente_a_frente(datos, dia, hora, zona):
    # Conservamos una fila por fuente, incluso cuando falta cobertura.
    franja = datos.loc[
        datos["dia"].eq(dia) & datos["hora"].eq(hora)
        & datos["distrito"].eq(zona) & datos["medio"].eq(TODOS)
    ].set_index("fuente")
    filas = []
    for fuente, (nombre, unidad, muestra) in INDICADORES.items():
        descripcion = "Sin datos"
        valor = None
        if fuente in franja.index:
            valor = franja.at[fuente, "valor"]
            cantidad = f"{franja.at[fuente, 'observaciones']:,.0f}".replace(",", ".")
            descripcion = f"{cantidad} {muestra}"
        filas.append({"Fuente": nombre, "Indicador": unidad, "Resultado": valor, "Cobertura": descripcion})
    st.dataframe(pd.DataFrame(filas), hide_index=True, column_config={
        "Resultado": st.column_config.NumberColumn(format="%.2f"),
    }, alt="Cinco indicadores para el mismo día, hora y distrito.")


def elegir_indicador(datos, clave):
    fuente = st.selectbox("Fuente del gráfico", list(INDICADORES), key=f"{clave}_fuente",
                          format_func=lambda codigo: INDICADORES[codigo][0])
    datos = datos.loc[datos["fuente"].eq(fuente)]
    medio = TODOS
    if fuente in ["encuesta", "clasificacion"]:
        medios = sorted(set(datos["medio"]) - {TODOS})
        nombres = MODOS if fuente == "encuesta" else CLASES
        medio = st.selectbox(
            "Medio de transporte" if fuente == "encuesta" else "Clase de vehículo",
            [TODOS] + medios, key=f"{clave}_medio_{fuente}",
            format_func=lambda codigo: "Todos" if codigo == TODOS else nombres.get(codigo, codigo),
        )
    return datos.loc[datos["medio"].eq(medio)].copy(), fuente


def mostrar_calor(datos, fuente):
    _, unidad, muestra = INDICADORES[fuente]
    if datos.empty:
        st.info("No hay datos para la fuente y zona elegidas.")
        return
    datos = datos.assign(Día=datos["dia"].map(dict(enumerate(DIAS, start=1))),
                         Hora=datos["hora"].map(lambda hora: f"{hora:02d}:00"))
    st.vega_lite_chart(datos, {
        "height": 265,
        "mark": "rect",
        "encoding": {
            "x": {"field": "Hora", "type": "ordinal", "sort": [f"{h:02d}:00" for h in range(24)],
                  "axis": {"title": None, "labelAngle": -45}},
            "y": {"field": "Día", "type": "ordinal", "sort": DIAS, "title": None},
            "color": {"field": "valor", "type": "quantitative", "title": unidad,
                      "scale": {"scheme": "teals"}, "legend": {"orient": "bottom"}},
            "tooltip": [{"field": "Día"}, {"field": "Hora"},
                        {"field": "valor", "type": "quantitative", "title": unidad, "format": ".2f"},
                        {"field": "observaciones", "type": "quantitative", "title": muestra, "format": ",d"}],
        },
    }, alt=f"{unidad} por día y hora para la fuente elegida.")


def mostrar_distritos(datos, fuente):
    _, unidad, muestra = INDICADORES[fuente]
    if datos.empty:
        st.info("No hay distritos con datos para esta fuente y franja.")
        return
    if MAPA_DISTRITOS.is_file():
        por_distrito = datos.set_index("distrito")
        formas = []
        for forma in leer_distritos():
            nombre = forma["properties"]["boroname"]
            codigo = nombre.lower().replace(" ", "_")
            valor, cantidad = None, None
            if codigo in por_distrito.index:
                valor = float(por_distrito.at[codigo, "valor"])
                cantidad = int(por_distrito.at[codigo, "observaciones"])
            formas.append({"type": "Feature", "geometry": forma["geometry"], "Distrito": nombre,
                           "valor": valor, "observaciones": cantidad})
        st.vega_lite_chart(spec={
            "data": {"values": formas}, "height": 340, "projection": {"type": "mercator"},
            "mark": {"type": "geoshape", "stroke": "#9099a4", "strokeWidth": 1},
            "encoding": {
                "color": {"condition": {"test": "isValid(datum.valor)", "field": "valor",
                                       "type": "quantitative", "title": unidad,
                                       "scale": {"scheme": "teals"}},
                          "value": "#c9cdd2"},
                "tooltip": [{"field": "Distrito"},
                            {"field": "valor", "type": "quantitative", "title": unidad, "format": ".2f"},
                            {"field": "observaciones", "type": "quantitative",
                             "title": muestra, "format": ",d"}],
            },
        }, alt=f"{unidad} por distrito para la franja elegida.")
        st.caption("Los distritos en gris carecen de observaciones para esta franja.")
    tabla = datos.assign(Distrito=datos["distrito"].map(DISTRITOS))
    st.dataframe(tabla[["Distrito", "valor", "observaciones"]], hide_index=True, column_config={
        "valor": st.column_config.NumberColumn(unidad, format="%.2f"),
        "observaciones": st.column_config.NumberColumn(muestra.capitalize(), format="localized"),
    }, alt="Indicador y cobertura por distrito.")


def mostrar_cruce(vista):
    st.caption(f"{ANIO} · Hora local de Nueva York · Cada indicador usa las fechas disponibles de su fuente.")
    if not ARCHIVO_CRUCE.is_file():
        st.info("Prepara los CSV y los perfiles de bus según el README. Después ejecuta "
                "`python -m backend.cruzar_fuentes` desde la raíz.")
        return

    datos = cargar_cruce(ARCHIVO_CRUCE, ARCHIVO_CRUCE.stat().st_mtime_ns)
    with st.container(border=True):
        filtros = st.columns(3)
        dia = filtros[0].selectbox("Día", range(1, 8), index=1, key="cruce_dia",
                                   format_func=lambda n: DIAS[n - 1])
        hora = filtros[1].selectbox("Hora", range(24), index=8, key="cruce_hora",
                                    format_func=lambda h: f"{h:02d}:00")
        zonas = {CIUDAD: "Toda la cobertura", **DISTRITOS}
        zona = filtros[2].selectbox("Distrito de la comparación", list(zonas), key="cruce_zona",
                                    format_func=zonas.get)
    st.subheader("Cinco fuentes en la misma franja")
    mostrar_frente_a_frente(datos, dia, hora, zona)
    st.caption("Cada fila conserva su unidad. La tabla relaciona franjas y zonas de 2024. "
               "Las observaciones pueden corresponder a fechas, personas o tramos distintos.")
    with st.expander("Cómo se comparan las fuentes"):
        st.write("La encuesta promedia la duración con los pesos de cada viaje. Autobuses muestra "
                 "minutos adicionales frente a la referencia histórica. Metro suma las entradas de la "
                 "franja en cada fecha y promedia esos totales. Tráfico suma cuatro conteos de 15 minutos "
                 "del mismo tramo y petición. Clasificación suma las clases observadas antes de promediar.")
        st.write("En 2024, los registros de clasificación van de febrero a abril y los viajes "
                 "incluidos de la encuesta, de mayo a julio. El cruce describe perfiles semanales históricos.")

    st.subheader("Perfil semanal por fuente" if vista == "Semana" else "Indicador por distrito")
    elegido, fuente = elegir_indicador(datos, vista)
    if fuente == "clasificacion":
        st.caption("El total suma las clases registradas por tramo y hora. "
                   "El distrito requiere coincidencia de código, vía, extremos y sentido con el archivo de tráfico.")
    if vista == "Semana":
        mostrar_calor(elegido.loc[elegido["distrito"].eq(zona)], fuente)
    else:
        mostrar_distritos(elegido.loc[elegido["dia"].eq(dia) & elegido["hora"].eq(hora)
                                     & elegido["distrito"].isin(DISTRITOS)], fuente)
