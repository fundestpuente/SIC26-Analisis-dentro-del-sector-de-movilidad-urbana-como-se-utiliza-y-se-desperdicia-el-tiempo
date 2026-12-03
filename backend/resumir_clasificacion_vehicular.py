from pathlib import Path

import pandas as pd

raiz = Path(__file__).resolve().parents[1]
procesados = raiz / 'data' / 'processed'
salida = procesados / 'analisis_clasificacion_vehicular'
salida.mkdir(parents=True, exist_ok=True)

archivo = procesados / 'nyc_vehicle_counts_clean.csv'
if not archivo.is_file():
    print('Primero genera el CSV limpio con python src/scripts/normalize_vehicle_counts.py.')
    quit(1)

# Cada fila del CSV es una clase. Sumamos las clases para obtener el total del tramo y hora.
df = pd.read_csv(archivo, parse_dates=['Date'])
tramo_hora = ['SegmentID', 'Roadway Name', 'From', 'To', 'Direction', 'Date', 'Hour', 'Time_Range']
horas = df.groupby(tramo_hora, dropna=False, as_index=False)['Vehicle_Count'].sum()
horas['Is_Weekend'] = horas['Date'].dt.day_of_week.ge(5)

# 1. Perfil horario de los conteos de vehículos
resumen_hora = (
    horas.groupby(['Hour', 'Time_Range'], as_index=False)['Vehicle_Count']
    .agg(Promedio_Vehiculos='mean', Total_Vehiculos='sum', Mediana='median')
    .sort_values('Hour')
)
resumen_hora.to_csv(salida / 'dashboard_perfil_horario.csv', index=False)

# 2. Composición por tipo de vehículo (para gráfica de barras o dona)
resumen_vehiculo = (
    df.groupby('Veh Class Type', as_index=False)['Vehicle_Count']
    .agg(Total_Vehiculos='sum', Promedio_Horario='mean')
    .sort_values('Total_Vehiculos', ascending=False)
)
resumen_vehiculo['Porcentaje'] = (
    resumen_vehiculo['Total_Vehiculos'] / resumen_vehiculo['Total_Vehiculos'].sum() * 100
).round(2)
resumen_vehiculo.to_csv(salida / 'dashboard_tipo_vehiculo.csv', index=False)

# 3. De lunes a viernes frente al fin de semana. El archivo no distingue feriados.
resumen_semana = (
    horas.groupby(['Is_Weekend', 'Hour'], as_index=False)['Vehicle_Count']
    .mean()
    .rename(columns={'Vehicle_Count': 'Promedio_Vehiculos'})
)
resumen_semana['Tipo_Dia'] = resumen_semana['Is_Weekend'].map({False: 'Lunes a viernes', True: 'Fin de semana'})
resumen_semana.to_csv(salida / 'dashboard_laboral_vs_finde.csv', index=False)

# 4. Las 20 combinaciones de vía y sentido con más vehículos por tramo y hora
resumen_vias = (
    horas.groupby(['Roadway Name', 'Direction'], as_index=False)['Vehicle_Count']
    .agg(Promedio_Horario='mean', Maximo_Registrado='max', Registros='count')
    .sort_values('Promedio_Horario', ascending=False)
    .head(20)
)
resumen_vias.to_csv(salida / 'dashboard_top_vias.csv', index=False)
