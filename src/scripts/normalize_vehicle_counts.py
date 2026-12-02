from pathlib import Path

import pandas as pd

raiz = Path(__file__).resolve().parents[2]
original = raiz / 'data' / 'raw' / 'vehicle_classification_counts.csv'
salida = raiz / 'data' / 'processed' / 'nyc_vehicle_counts_clean.csv'

# Abrimos el archivo original con los conteos por clase y por hora.
if not original.is_file():
    print(f"Falta el CSV original de clasificación vehicular en {original}.")
    quit(1)
df = pd.read_csv(original, low_memory=False)

# 2. Normalizar nombres de columnas
df.columns = df.columns.str.strip()
df = df.rename(columns={'12:00-1:00 AM': '12:00-1:00AM'})

# 3. Limpiar espacios extra en columnas de texto
text_cols = ['Roadway Name', 'From', 'To', 'Direction', 'Veh Class Type']
for col in text_cols:
    df[col] = df[col].astype(str).str.strip().str.replace(r'\s+', ' ', regex=True)

# 4. Estandarizar categorías de vehículos
veh_map = {
    'Auto': 'Autos',
    'Taxi': 'Taxis',
    'Commercial': 'Commercial Vehicle',
    'Trucks': 'Other/General Trucks'
}
df['Veh Class Type'] = df['Veh Class Type'].replace(veh_map)

# 5. Convertir Date a formato datetime
df['Date'] = pd.to_datetime(df['Date'], format='%m/%d/%Y', errors='coerce')

# 6. Quitar comas y convertir las 24 columnas horarias a numérico
id_cols = ['SegmentID', 'Roadway Name', 'From', 'To', 'Direction', 'Date', 'Veh Class Type']
hour_cols = [c for c in df.columns if c not in id_cols]

for col in hour_cols:
    df[col] = pd.to_numeric(
        df[col].astype(str).str.replace(',', '', regex=False).str.strip(),
        errors='coerce'
    )

# 7. Eliminar duplicados exactos y consolidar claves duplicadas
df = df.drop_duplicates()
df = df.groupby(id_cols, as_index=False)[hour_cols].mean()

# 8. Transformar a formato largo
df_long = df.melt(
    id_vars=id_cols,
    value_vars=hour_cols,
    var_name='Time_Range',
    value_name='Vehicle_Count'
)

# 9. Eliminar horas sin medición (NaN) y convertir conteo a entero
df_long = df_long.dropna(subset=['Vehicle_Count']).copy()
df_long['Vehicle_Count'] = df_long['Vehicle_Count'].round().astype(int)

# 10. Crear variables temporales útiles para EDA y dashboard
hour_order = {col: i for i, col in enumerate(hour_cols)}
df_long['Hour'] = df_long['Time_Range'].map(hour_order)
df_long['Year'] = df_long['Date'].dt.year
df_long['Month'] = df_long['Date'].dt.month
df_long['Day_of_Week'] = df_long['Date'].dt.day_name()
df_long['Is_Weekend'] = df_long['Date'].dt.day_of_week >= 5

# Guardar dataset limpio
salida.parent.mkdir(parents=True, exist_ok=True)
df_long.to_csv(salida, index=False, encoding='utf-8-sig')
