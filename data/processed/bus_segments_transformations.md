# Transformaciones aplicadas a bus_segments

## Fuente
- MTA Bus Route Segment Speeds 2023-2024.
- https://data.ny.gov/Transportation/MTA-Bus-Route-Segment-Speeds-2023-2024/58t6-89vi/about_data

## Unidades
- `Road Distance` (millas) → `distance_km` = valor × 1.609344.
- `Average Road Speed` (mph) → `avg_speed_kmh` = valor × 1.609344.
- `Average Travel Time` (minutos) → `avg_travel_time_min` sin cambio.
- `Bus Trip Count` → `trip_count` entero.

## Tiempo
- `Day of Week` → `day_of_week` entero 1-7 (lunes=1).
- `Hour of Day` → `hour` entero 0-23.
- `interval_min` = 60 porque el dataset es horario.
- No se construyen fechas exactas a partir de `Timestamp`.

## Categorías
- `Borough`: {'Bronx': 'bronx', 'Brooklyn': 'brooklyn', 'Manhattan': 'manhattan', 'Queens': 'queens', 'Staten Island': 'staten_island', 'Other': 'other'}
- `Route Type`: {'Express': 'express', 'Limited': 'limited', 'Local': 'local', 'SBS': 'sbs', 'School': 'school', 'School Limited': 'school_limited'}
- `Direction`: se conserva E/N/S/W.

## Columnas eliminadas
- `Timestamp`: redundante con año, mes, día 01 y hora.
- `Timepoint Stop Georeference` y `Next Timepoint Stop Georeference`: redundantes con las coordenadas.

## Columnas añadidas
- `segment_id`: ruta|sentido|parada inicial|parada final.
- `transport_mode`: siempre `bus`.
- `is_weekend`: sábado o domingo.
- `has_complete_coordinates`: las cuatro coordenadas no son nulas.

## Nulos
- Se conservan los nulos de las paradas sin nombre/coordenadas.
- No se imputan valores.
- `has_complete_coordinates=False`: 4,392 registros con coordenadas incompletas.

## Duplicados
- Se eliminan solo duplicados exactos (todas las columnas iguales).
- Los registros con la misma clave compuesta pero métricas distintas se conservan.

## Atípicos
- Se reportan con IQR y percentiles.
- No se eliminan: velocidades bajas y tiempos altos pueden ser congestionamiento real.

## Lectura del CSV
- Para conservar los identificadores como texto: `dtype={'route_id':'string','from_stop_id':'string','to_stop_id':'string'}`.
- En CSV los booleanos se escriben como `true`/`false`; en Parquet son booleanos nativos.
