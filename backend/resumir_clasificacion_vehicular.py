from pathlib import Path

import pandas as pd

raiz = Path(__file__).resolve().parents[1]
procesados = raiz / 'data' / 'processed'
salida = procesados / 'analisis_clasificacion_vehicular'
salida.mkdir(parents=True, exist_ok=True)

# Leemos los conteos limpios para preparar las tablas de consulta.
df = pd.read_csv(procesados / 'nyc_vehicle_counts_clean.csv', parse_dates=['Date'])

# 1. Perfil horario de los conteos de vehículos
resumen_hora = (
    df.groupby(['Hour', 'Time_Range'], as_index=False)['Vehicle_Count']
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

# 3. Día laboral vs. Fin de semana por hora (para gráfica comparativa)
resumen_semana = (
    df.groupby(['Is_Weekend', 'Hour'], as_index=False)['Vehicle_Count']
    .mean()
    .rename(columns={'Vehicle_Count': 'Promedio_Vehiculos'})
)
resumen_semana['Tipo_Dia'] = resumen_semana['Is_Weekend'].map({False: 'Laboral', True: 'Fin de semana'})
resumen_semana.to_csv(salida / 'dashboard_laboral_vs_finde.csv', index=False)

# 4. Las 20 combinaciones de vía y sentido con más vehículos por registro
resumen_vias = (
    df.groupby(['Roadway Name', 'Direction'], as_index=False)['Vehicle_Count']
    .agg(Promedio_Horario='mean', Maximo_Registrado='max', Registros='count')
    .sort_values('Promedio_Horario', ascending=False)
    .head(20)
)
resumen_vias.to_csv(salida / 'dashboard_top_vias.csv', index=False)
