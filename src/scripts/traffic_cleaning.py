from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[2]
RAW = RAIZ / "data" / "raw" / "traffic_volume.csv"
PROCESSED = RAIZ / "data" / "processed" / "traffic_volume_clean.csv"
if not RAW.is_file():
    print(f"Falta el CSV original de volumen de tráfico en {RAW}.")
    quit(1)
PROCESSED.parent.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW, dtype={"Vol": "string"}, low_memory=False)
print("Primeras cinco filas:")
print(df.head())
print("\nDimensiones originales:", df.shape)
print("\nColumnas:", df.columns.tolist())
df.info()
print("\nValores faltantes:")
print(df.isna().sum())
print("\nFilas completamente duplicadas:", df.duplicated().sum())

# LIMPIEZA DE VOLUMEN Y VALORES FALTANTES
print("Tipo original de Vol:", df["Vol"].dtype)
print("Valores con separadores de miles:", df["Vol"].str.contains(",", na=False).sum())
df["Vol"] = pd.to_numeric(
    df["Vol"].str.replace(",", "", regex=False), errors="coerce"
).astype("Int64")
print("Volumen negativo:", df["Vol"].lt(0).sum())
print("Volumen igual a cero:", df["Vol"].eq(0).sum())

df["FlagInvalidVolume"] = df["Vol"].isna() | df["Vol"].lt(0).fillna(False)
df.loc[df["FlagInvalidVolume"], "Vol"] = pd.NA
df["FlagMissingToSt"] = df["toSt"].isna()
print("Valores nulos en Vol:", df["Vol"].isna().sum())
print("Calles finales faltantes:", df["FlagMissingToSt"].sum())

# TRANSFORMACIÓN DE FECHAS Y REVISIÓN DE CLAVES
df["DateTime"] = pd.to_datetime({
    "year": df["Yr"], "month": df["M"], "day": df["D"],
    "hour": df["HH"], "minute": df["MM"]
}, errors="coerce")
print("Fechas invalidas:", df["DateTime"].isna().sum())
print("Primera fecha:", df["DateTime"].min())
print("Ultima fecha:", df["DateTime"].max())

df["FlagNonQuarterHour"] = ~df["MM"].isin([0, 15, 30, 45])
print("Minutos fuera de las marcas esperadas:", df["FlagNonQuarterHour"].sum())

clave = ["RequestID", "SegmentID", "DateTime", "Direction"]
df["FlagRepeatedKey"] = df.duplicated(subset=clave, keep=False)
print("Registros con claves repetidas:", df["FlagRepeatedKey"].sum())
print(df.loc[df["FlagRepeatedKey"], clave + ["Vol"]]
      .sort_values(clave).head(10).to_string(index=False))

# VALIDACIÓN Y EXPORTACIÓN
df["ValidFor15MinAnalysis"] = (
    df["DateTime"].notna()
    & df["Vol"].notna()
    & ~df["FlagNonQuarterHour"]
    & ~df["FlagRepeatedKey"]
)
print("Total de registros:", len(df))
print("Registros validos para el analisis:", df["ValidFor15MinAnalysis"].sum())
print("Registros pendientes de revision:", (~df["ValidFor15MinAnalysis"]).sum())
print("Porcentaje de registros validos:", round(df["ValidFor15MinAnalysis"].mean() * 100, 2))
print("Dimensiones finales:", df.shape)

df.to_csv(PROCESSED, index=False)
print("Dataset limpio guardado correctamente:", PROCESSED)

