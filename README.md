# Titulo: Análisis dentro del sector de movilidad urbana, como se utiliza y se desperdicia el tiempo en cada trayecto.  

**Curso:** Samsung Innovation Campus – Módulo de Python (Ecuador 2026)  
**Sección:** EC-A


---

## 👥 Integrantes del Grupo
- Galileo Donoso
- Carlos Manotoa
- Bryan Guerra
- Gabriela Galarza
- Mateo Cevallos

---

## 📝 Descripción del Proyecto
Es un proyecto de ciencia de datos enfocado en analizar el impacto de la movilidad urbana en el tiempo cotidiano de los habitantes de Nueva York, tomando como punto de partida el funcionamiento de su sistema de transporte público y particular. La iniciativa surge de una problemática presente en las grandes ciudades: el tiempo que las personas destinan a sus desplazamientos y cómo los retrasos, las variaciones en los tiempos de recorrido y la imprevisibilidad del transporte pueden afectar sus actividades diarias.

Mediante el uso de Python y técnicas de análisis de datos, se recopilará, procesará y estudiará información proveniente de fuentes públicas relacionadas con la movilidad de Nueva York. Se aplicarán procedimientos de limpieza y transformación de datos, análisis exploratorio (EDA), estadística descriptiva y visualización, con el propósito de identificar patrones de comportamiento, tendencias temporales y diferencias en la eficiencia de los desplazamientos según el tipo de transporte y horarios.

Uno de los elementos centrales del proyecto será el desarrollo de un indicador propio denominado Índice de Tiempo Perdido, orientado a cuantificar las diferencias entre los tiempos de desplazamiento esperados y los observados. Este indicador permitirá estudiar no solamente la duración de los recorridos, sino también la variabilidad e imprevisibilidad que experimentan los habitantes.

Como resultado, se busca desarrollar un dashboard interactivo que permita explorar los hallazgos mediante gráficos, comparaciones e indicadores estadísticos. De esta manera, la información obtenida podrá convertirse en conocimiento útil para comprender las dinámicas de movilidad urbana e identificar oportunidades de mejora en la planificación y gestión del transporte.

El propósito principal es demostrar cómo la ciencia de datos puede transformar registros cotidianos en información significativa para la toma de decisiones. Más allá de medir cuánto tarda una persona en llegar a su destino, el proyecto busca responder una pregunta fundamental: ¿cuánto tiempo de nuestras vidas estamos perdiendo debido a la forma en que nos movilizamos por la ciudad

---

## ⚙️ Instrucciones de Instalación y Ejecución

### Instalación y datos

Usa Python 3.13 o posterior. Desde la raíz del proyecto, activa tu entorno virtual e instala las dependencias con `python -m pip install -r requirements.txt`. La encuesta de movilidad ya viene en el repositorio.

Para reproducir el panel completo desde una copia nueva, descarga los siguientes archivos y guárdalos con estos nombres.

| Descarga | Ruta en el proyecto |
| --- | --- |
| [MTA Bus Route Segment Speeds 2023–2024](https://data.ny.gov/Transportation/MTA-Bus-Route-Segment-Speeds-2023-2024/58t6-89vi) | `data/raw/mta_bus_2023_2024.csv` |
| [Automated Traffic Volume Counts](https://data.cityofnewyork.us/Transportation/Automated-Traffic-Volume-Counts/7ym2-wayt) | `data/raw/traffic_volume.csv` |
| [Vehicle Classification Counts 2011–2025](https://data.cityofnewyork.us/Transportation/Vehicle-Classification-Counts-2011-2025-/96ay-ea4r) | `data/raw/vehicle_classification_counts.csv` |

Ejecuta los comandos desde la raíz. El script de metro descarga un resumen oficial de 2024 y necesita conexión en ese paso. Las descargas de los portales pueden incluir actualizaciones respecto a las copias con las que se hizo el análisis.

```bash
python src/scripts/normalize_buses.py
python backend/analizar_buses.py
python src/scripts/traffic_cleaning.py
python src/scripts/normalize_vehicle_counts.py
python src/scripts/normalize_metro_2024.py
python -m backend.cruzar_fuentes
python -m streamlit run frontend/app.py
```

Si ya estás en la carpeta `frontend/` con el entorno virtual activo, puedes abrir la aplicación con `streamlit run app.py`.

Si ya tienes `data/processed/bus_segments.csv`, puedes empezar por `python backend/analizar_buses.py`. Ese comando genera el resumen, el catálogo de tramos y un CSV por ruta en `data/processed/analisis_buses/`. La vista **Rutas de autobús** usa esos archivos.

Abre **Minutos adicionales por ruta** dentro de **Rutas de autobús** para ordenar las rutas y consultar su cobertura. Para cada ruta, se dividen los minutos adicionales acumulados por el total de recorridos de tramo. Los meses son los que tienen observaciones en al menos uno de los tramos incluidos.

En la pestaña **Mapa** puedes filtrar por día y hora. Cada línea une las dos paradas de referencia y su color muestra los minutos adicionales por recorrido. El mapa usa las coordenadas del CSV. Si ya tenías resultados de una versión anterior, ejecuta de nuevo `python backend/analizar_buses.py` para incluirlas.

En **Comparar rutas** elige dos servicios de rutas distintas que conecten las mismas paradas en el mismo orden. La tabla muestra la distancia y el tiempo promedio a bordo para el día y la hora elegidos. Se necesitan al menos tres meses en común, con el mismo peso para cada mes. Si actualizas desde una versión anterior, vuelve a generar el catálogo para incorporar los códigos de parada y las distancias.

### Comparación entre medios

**Panorama** y **Comparar medios** usan `data/processed/mobility_trips.csv`. En **Semana** y **Mapa**, elige **Encuesta de movilidad** para consultar la actividad y duración por medio o la proporción de viajes que parte de cada distrito. Los límites provienen de [NYC Open Data](https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne).

Para comparar duraciones, indica también los distritos de origen y destino y la distancia aproximada. La encuesta aporta viajes completos y sus pesos. El promedio ponderado es la suma de los tiempos multiplicados por sus pesos, dividida por la suma de los pesos. Para sugerir un medio, dos opciones deben tener al menos 20 viajes observados y 10 efectivos cada una, con un máximo del 25 % del peso en un solo viaje. La muestra efectiva es el cuadrado de la suma de los pesos dividido por la suma de sus cuadrados. Si la cobertura es insuficiente se muestra una posibilidad histórica, si hay observaciones.

El comparador empieza con la hora exacta. Puedes incluir la hora anterior y la siguiente del mismo día para ampliar la muestra. Los indicadores de duración usan viajes positivos de menos de 24 horas. La sugerencia también comprueba si quitar un viaje cambia el orden de los medios con muestra suficiente. Es una regla exploratoria y las diferencias siguen siendo históricas.

### Cruce de las cinco fuentes

Desde la raíz del proyecto y con el entorno virtual activo, ejecuta `python -m backend.cruzar_fuentes` después de preparar los CSV normalizados y los perfiles de autobuses. Genera `data/processed/cruce_fuentes_2024.csv`. Repite el comando cuando cambien las fuentes. Streamlit abre solo el CSV resumido para este cruce.

En **Semana** y **Mapa**, selecciona **Cinco fuentes**. La tabla alinea los indicadores de 2024 por día de la semana, hora local de Nueva York y distrito cuando hay cobertura. La encuesta aporta minutos por viaje, autobuses aporta minutos adicionales por recorrido de tramo y metro aporta entradas promedio por hora y fecha observada (modo `subway`). Las dos fuentes viales aportan vehículos por tramo y hora, usando las cuatro mediciones de 15 minutos en tráfico y la suma de clases registradas en clasificación.

Para asignar distrito a la clasificación vehicular se exige coincidencia de código de segmento, nombre de vía, extremos y sentido con el archivo de tráfico. Las observaciones sin distrito confirmado contribuyen al perfil de toda la cobertura. Cada fuente conserva su unidad y fechas observadas. En 2024, la encuesta se realizó de mayo a julio y la clasificación tiene mediciones de febrero a abril. El cruce permite comparar sus perfiles semanales históricos.

La cobertura de metro se valida por fecha, hora local y distrito con el [archivo oficial de MTA](https://data.ny.gov/Transportation/MTA-Subway-Hourly-Ridership-2020-2024/wujg-7c2s). El resumen usa el modo `subway`, que cubre cuatro distritos. El notebook y el CSV limpio compartido por el equipo quedan como referencia del análisis original.

### Clasificación vehicular

El archivo original va en `data/raw/vehicle_classification_counts.csv`. El CSV limpio, `data/processed/nyc_vehicle_counts_clean.csv`, contiene conteos por tramo, sentido, fecha, hora y clase de vehículo. Los resúmenes quedan en `data/processed/analisis_clasificacion_vehicular/` y los gráficos de referencia en `graphs/clasificacion_vehicular/`.

Para regenerar el CSV limpio y los resúmenes desde la raíz del proyecto, ejecuta estos comandos con el entorno virtual activo.

```bash
python src/scripts/normalize_vehicle_counts.py
python backend/resumir_clasificacion_vehicular.py
```

Esta fuente mide volumen vehicular en los tramos y horarios observados. El panel usa el CSV limpio para calcular el perfil por clase de vehículo.

### Indicadores de autobuses

- Cada franja representa una combinación de mes, día de la semana y hora local de Nueva York. Para juntar promedios de la misma franja se multiplica cada tiempo por su número de recorridos. Se suman los productos y se dividen por el total de recorridos.
- La referencia es el percentil 25 de los promedios de las franjas con al menos 10 recorridos. El tramo, servicio y orden deben tener datos de al menos 6 meses. Si el grupo tiene más de una distancia al metro, se excluye del análisis porque la fuente no identifica el camino recorrido.
- Los minutos adicionales son la diferencia positiva entre el tiempo observado y la referencia. El índice es el total de minutos adicionales dividido por el total de minutos de referencia, expresado como porcentaje.
- Para comparar dos horas se usa el mismo día de la semana y al menos 3 meses presentes en ambas horas. Cada mes tiene el mismo peso en esta comparación. Los filtros y la tabla de tramos muestran su cobertura.
- Los resultados describen tiempos históricos de autobuses entre paradas de referencia. El conteo corresponde a recorridos por tramo y la estimación recoge diferencias respecto a la referencia histórica.

---

## Estructura del proyecto

```text
├── src/scripts/             # Scripts y notebooks de normalización
├── backend/
│   ├── analizar_buses.py    # Consultas y resultados precalculados de autobuses
│   └── comparar_movilidad.py # Lectura y cálculos de la encuesta de movilidad
├── frontend/
│   ├── app.py              # Entrada de Streamlit y pantallas de autobuses
│   └── vista_movilidad.py  # Mapa y comparación entre medios
├── data/
│   ├── raw/                # Datos originales
│   ├── processed/          # Datos normalizados y resultados de análisis
│   └── reference/          # Límites de los distritos para el mapa
├── graphs/                 # Gráficos del proyecto
└── requirements.txt
```

---

## ✅ Herramientas Implementadas
- **Lenguaje:** Python 3.13+
- **Librerías principales:** `pandas, numpy, matplotlib, seaborn`
- **Otras herramientas:** `Jupyter Notebook / VS Code, Git + GitHub`

---

## 🌱 Impacto del Proyecto
El proyecto busca generar un impacto social e informativo al visibilizar la perdida temporal que representa la movilidad urbana en la vida cotidiana de los habitantes de Nueva York. Sus resultados permitirán comprender mejor las dificultades asociadas a los desplazamientos y reconocer cómo estas pueden influir en el aprovechamiento del tiempo personal, académico y laboral.

Asimismo, pretende aportar una perspectiva diferente sobre la planificación urbana, ofreciendo información que pueda servir de referencia para usuarios, investigadores y entidades relacionadas con el transporte. De esta manera, el proyecto busca promover una mayor conciencia sobre el valor del tiempo y la importancia de construir ciudades con sistemas de movilidad más eficientes y predecibles.
