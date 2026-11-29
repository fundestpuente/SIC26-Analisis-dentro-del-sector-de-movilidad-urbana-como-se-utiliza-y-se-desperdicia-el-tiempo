# Automated Traffic Volume Counts

Responsable: Gabriela Galarza

## Fuente de datos

NYC Open Data - Department of Transportation.

https://data.cityofnewyork.us/Transportation/Automated-Traffic-Volume-Counts/7ym2-wayt/about_data

Descargar el CSV original y guardarlo como:

data/raw/traffic_volume.csv

## Ejecución desde la raíz del proyecto

python src/scripts/traffic_cleaning.py

python src/scripts/traffic_analysis.py

También se puede ejecutar el notebook traffic_analysis.ipynb.

## Resultados

- Registros originales: 1875154
- Registros válidos según los criterios establecidos: 1861990
- Registros pendientes de revisión: 13164
- Porcentaje válido: 99.3%
- Variables originales: 14
- Variables finales: 20
- Gráficos generados: 7

El dataset permite analizar el volumen vehicular por horario,
distrito, día de la semana y año.

No contiene mediciones directas de velocidad ni tiempos de viaje.

Los CSV no se incluyen en GitHub debido a su tamaño.
