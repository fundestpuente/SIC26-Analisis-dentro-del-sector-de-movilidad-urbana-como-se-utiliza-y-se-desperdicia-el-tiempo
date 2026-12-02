# El costo invisible del tráfico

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

## Qué muestra el proyecto

Analizamos la movilidad de Nueva York con cinco fuentes públicas. El Índice de Tiempo Perdido estima los minutos adicionales de cada tramo de autobús respecto a su propia referencia histórica. Las demás fuentes aportan duración de viajes encuestados, entradas estimadas al metro y conteos de vehículos.

Para empezar la revisión, abre el [notebook del equipo](notebooks/analisis_movilidad.ipynb). Tiene una sección por integrante, ejemplos de las columnas y una tabla que cruza las cinco fuentes. El panel permite cambiar los filtros y explorar la cobertura.

## Ejecución

### Instalación y datos

La instalación y la ejecución se verificaron con Python 3.14. Abre una terminal en la raíz del proyecto y prepara el entorno virtual.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

En Windows con PowerShell, activa el entorno con `.venv\Scripts\Activate.ps1`. Para ejecutar el notebook en VS Code, habilita la extensión Jupyter, instala el kernel con `python -m pip install ipykernel` y selecciona el intérprete de `.venv`. Las explicaciones del notebook se pueden leer directamente en GitHub. Las celdas generan las tablas al ejecutarse con los CSV locales.

El CSV limpio de la [Encuesta de movilidad de 2024](https://data.cityofnewyork.us/Transportation/Citywide-Mobility-Survey-Trip-2024/wgnh-qwsg) ya viene en el repositorio. Si necesitas regenerarlo, guarda su CSV original como `data/raw/Citywide_Mobility_Survey_-_Trip_2024_20261127.csv` y ejecuta `python src/scripts/normalize_mobility.py`.

Para reproducir el panel completo desde una copia nueva, descarga los siguientes archivos y guárdalos con estos nombres.

| Descarga | Ruta en el proyecto |
| --- | --- |
| [MTA Bus Route Segment Speeds 2023–2024](https://data.ny.gov/Transportation/MTA-Bus-Route-Segment-Speeds-2023-2024/58t6-89vi) | `data/raw/mta_bus_2023_2024.csv` |
| [Automated Traffic Volume Counts](https://data.cityofnewyork.us/Transportation/Automated-Traffic-Volume-Counts/7ym2-wayt) | `data/raw/traffic_volume.csv` |
| [Vehicle Classification Counts 2011–2025](https://data.cityofnewyork.us/Transportation/Vehicle-Classification-Counts-2011-2025-/96ay-ea4r) | `data/raw/vehicle_classification_counts.csv` |

Ejecuta los comandos desde la raíz. El paso de metro descarga el resumen oficial de 2024 y requiere conexión. Los datos de autobuses ocupan varios GB y su preparación puede tardar. Los CSV nuevos se generan en local y Git los ignora. Las descargas de los portales pueden incluir actualizaciones y cambiar los resultados de ejemplo.

```bash
python src/scripts/normalize_buses.py
python backend/analizar_buses.py
python src/scripts/traffic_cleaning.py
python src/scripts/normalize_vehicle_counts.py
python src/scripts/normalize_metro_2024.py
python -m backend.cruzar_fuentes
python -m streamlit run frontend/app.py
```

Si los datos ya están generados, ejecuta solo el último comando. Si estás en `frontend/` con el entorno virtual activo, usa `streamlit run app.py`. Abre la dirección que imprime Streamlit, normalmente `http://localhost:8501`.

Si ya tienes `data/processed/bus_segments.csv`, puedes empezar por `python backend/analizar_buses.py`. Ese comando genera el resumen, el catálogo de tramos y un CSV por ruta en `data/processed/analisis_buses/`. La vista **Rutas de autobús** usa esos archivos.

Abre **Minutos adicionales por ruta** dentro de **Rutas de autobús** para ordenar las rutas y consultar su cobertura. Para cada ruta, se dividen los minutos adicionales acumulados por el total de recorridos de tramo. Los meses son los que tienen observaciones en al menos uno de los tramos incluidos.

En **Rutas de autobús → Mapa** puedes filtrar por día y hora. Cada línea une las dos paradas de referencia y su color muestra los minutos adicionales por recorrido. El mapa usa las coordenadas del CSV. Si tu catálogo es de una versión anterior, ejecuta de nuevo `python backend/analizar_buses.py` para incluirlas.

En **Comparar rutas** elige dos servicios de rutas distintas que conecten las mismas paradas en el mismo orden. La tabla muestra la distancia y el tiempo promedio a bordo para el día y la hora elegidos. Se necesitan al menos tres meses en común, con el mismo peso para cada mes. Si actualizas desde una versión anterior, vuelve a generar el catálogo para incorporar los códigos de parada y las distancias.

### Recorrido para la revisión

1. En **Panorama** revisa la distribución de los viajes de la encuesta. Esta vista está disponible al clonar el repositorio.
2. En **Semana → Cinco fuentes**, elige **martes, 08:00, Brooklyn** para reproducir el ejemplo del notebook. Cambia la fuente del gráfico para explorar las franjas.
3. En **Mapa → Cinco fuentes**, usa el día y la hora para ver la distribución por distrito. El filtro de distrito se aplica a la tabla superior.
4. En **Comparar medios**, prueba **Queens → Queens**, martes a las **17:00**, de **1 a menos de 3 km**. Activa la opción de ampliar la franja y observa cómo cambia la cobertura.
5. En **Rutas de autobús**, elige una ruta y un tramo para ver el tiempo a bordo, la referencia y el índice.

### Comparación entre medios

**Panorama** y **Comparar medios** usan `data/processed/mobility_trips.csv`. En **Semana** y **Mapa**, elige **Encuesta de movilidad** para consultar la actividad y duración por medio o la proporción de viajes que parte de cada distrito. Los límites provienen de [NYC Open Data](https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne).

Para comparar duraciones, indica también los distritos de origen y destino y la distancia aproximada. La encuesta aporta viajes completos y sus pesos. El promedio ponderado es la suma de los tiempos multiplicados por sus pesos, dividida por la suma de los pesos. Para sugerir un medio, dos opciones deben tener al menos 20 viajes observados y 10 efectivos cada una, con un máximo del 25 % del peso en un solo viaje. La muestra efectiva es el cuadrado de la suma de los pesos dividido por la suma de sus cuadrados. Si la cobertura es insuficiente se muestra una posibilidad histórica, si hay observaciones.

El comparador empieza con la hora exacta. Puedes incluir la hora anterior y la siguiente del mismo día para ampliar la muestra. Los indicadores de duración usan viajes positivos de menos de 24 horas. La sugerencia también comprueba si quitar un viaje cambia el orden de los medios con muestra suficiente. Es una regla exploratoria y las diferencias siguen siendo históricas.

### Cruce de las cinco fuentes

Desde la raíz del proyecto y con el entorno virtual activo, ejecuta `python -m backend.cruzar_fuentes` después de preparar los CSV normalizados y los perfiles de autobuses. Genera `data/processed/cruce_fuentes_2024.csv`. Repite el comando cuando cambien las fuentes. Streamlit abre solo el CSV resumido para este cruce.

En **Semana** y **Mapa**, selecciona **Cinco fuentes**. La tabla alinea los indicadores de 2024 por día de la semana, hora local de Nueva York y distrito cuando hay cobertura. La encuesta aporta minutos por viaje, autobuses aporta minutos adicionales por recorrido de tramo y metro aporta entradas promedio por hora y fecha observada (modo `subway`). Las dos fuentes viales aportan vehículos por tramo y hora, usando las cuatro mediciones de 15 minutos en tráfico y la suma de clases registradas en clasificación.

Para asignar distrito a la clasificación vehicular se exige coincidencia de código de segmento, nombre de vía, extremos y sentido con el archivo de tráfico. Las observaciones sin distrito confirmado contribuyen al perfil de toda la cobertura. Cada fuente conserva su unidad y fechas observadas. En 2024, la encuesta se realizó de mayo a julio y la clasificación tiene mediciones de febrero a abril. El cruce permite comparar sus perfiles semanales históricos.

La cobertura de metro se valida por fecha, hora local y distrito con el [archivo oficial de MTA](https://data.ny.gov/Transportation/MTA-Subway-Hourly-Ridership-2020-2024/wujg-7c2s). El resumen usa el modo `subway`, que cubre cuatro distritos. La preparación del metro se explica en el [notebook del equipo](notebooks/analisis_movilidad.ipynb).

### Clasificación vehicular

El archivo original va en `data/raw/vehicle_classification_counts.csv`. El CSV limpio, `data/processed/nyc_vehicle_counts_clean.csv`, contiene conteos por tramo, sentido, fecha, hora y clase de vehículo. Los resúmenes quedan en `data/processed/analisis_clasificacion_vehicular/` y los gráficos de referencia en `graphs/clasificacion_vehicular/`.

Para regenerar el CSV limpio y los resúmenes desde la raíz del proyecto, ejecuta estos comandos con el entorno virtual activo.

```bash
python src/scripts/normalize_vehicle_counts.py
python backend/resumir_clasificacion_vehicular.py
```

Esta fuente mide volumen vehicular en los tramos y horarios observados. El panel usa el CSV limpio para calcular el perfil por clase de vehículo. Las tablas auxiliares de perfil horario, días y vías suman primero las clases de cada tramo y hora. La composición por tipo de vehículo usa los conteos de cada clase.

### Indicadores de autobuses

- Cada franja representa una combinación de mes, día de la semana y hora local de Nueva York. Para juntar promedios de la misma franja se multiplica cada tiempo por su número de recorridos. Se suman los productos y se dividen por el total de recorridos.
- La referencia es el percentil 25 de los promedios de las franjas con al menos 10 recorridos. El tramo, servicio y orden deben tener datos de al menos 6 meses. Si el grupo tiene más de una distancia al metro, se excluye del análisis porque la fuente no identifica el camino recorrido.
- Los minutos adicionales son la diferencia positiva entre el tiempo observado y la referencia. El índice es el total de minutos adicionales dividido por el total de minutos de referencia, expresado como porcentaje.
- Para comparar dos horas se usa el mismo día de la semana y al menos 3 meses presentes en ambas horas. Cada mes tiene el mismo peso en esta comparación. Los filtros y la tabla de tramos muestran su cobertura.
- Los resultados describen tiempos históricos de autobuses entre paradas de referencia. El conteo corresponde a recorridos por tramo y la estimación recoge diferencias respecto a la referencia histórica.

---

## Estructura del proyecto

El [notebook del equipo](notebooks/analisis_movilidad.ipynb) presenta las cinco fuentes, sus variables principales y un ejemplo del cruce. Ábrelo en Jupyter o VS Code y usa el entorno de Python del proyecto.

```text
├── notebooks/               # Análisis conjunto de las cinco fuentes
├── src/scripts/             # Scripts de normalización
├── backend/
│   ├── analizar_buses.py    # Consultas y resultados precalculados de autobuses
│   ├── comparar_movilidad.py # Lectura y cálculos de la encuesta de movilidad
│   └── cruzar_fuentes.py     # Resumen común que usan el notebook y el panel
├── frontend/
│   ├── app.py              # Entrada de Streamlit y pantallas de autobuses
│   ├── vista_movilidad.py  # Encuesta y comparación entre medios
│   └── vista_cruce.py      # Tabla y gráficos de las cinco fuentes
├── data/
│   ├── raw/                # Datos originales
│   ├── processed/          # Datos normalizados y resultados de análisis
│   └── reference/          # Límites de los distritos para el mapa
├── graphs/                 # Gráficos del proyecto
└── requirements.txt
```

---

## ✅ Herramientas Implementadas
- **Lenguaje:** Python, verificado con la versión 3.14.
- **Librerías principales:** Pandas, NumPy y Streamlit.
- **Otras herramientas:** `Jupyter Notebook / VS Code, Git + GitHub`

---

## 🌱 Impacto del Proyecto
El proyecto busca generar un impacto social e informativo al visibilizar la perdida temporal que representa la movilidad urbana en la vida cotidiana de los habitantes de Nueva York. Sus resultados permitirán comprender mejor las dificultades asociadas a los desplazamientos y reconocer cómo estas pueden influir en el aprovechamiento del tiempo personal, académico y laboral.

Asimismo, pretende aportar una perspectiva diferente sobre la planificación urbana, ofreciendo información que pueda servir de referencia para usuarios, investigadores y entidades relacionadas con el transporte. De esta manera, el proyecto busca promover una mayor conciencia sobre el valor del tiempo y la importancia de construir ciudades con sistemas de movilidad más eficientes y predecibles.
