import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

# Cargar el dataset limpio
df = pd.read_csv(
    "data/processed/traffic_volume_clean.csv",
    low_memory=False,
    parse_dates=["DateTime"]
)

# Seleccionar los registros que cumplen los criterios de calidad
df = df[df["ValidFor15MinAnalysis"] == True].copy()

print("Registros utilizados:", len(df))

# ESTADISTICA DESCRIPTIVA

print("\nEstadistica descriptiva del volumen de trafico:")
print(df["Vol"].describe())

print("\nMedia:")
print(df["Vol"].mean())

print("\nMediana:")
print(df["Vol"].median())

print("\nModa:")
print(df["Vol"].mode().tolist())

print("\nDesviacion estandar:")
print(df["Vol"].std())

print("\nVarianza:")
print(df["Vol"].var())

print("\nRango:")
print(df["Vol"].max() - df["Vol"].min())

# HISTOGRAMA DEL VOLUMEN VEHICULAR

plt.figure(figsize=(10, 6))

sns.histplot(df["Vol"], bins=100)

plt.title("Distribución del volumen de tráfico vehicular")
plt.xlabel("Vehículos por cada 15 minutos")
plt.ylabel("Frecuencia")
plt.tight_layout()

plt.savefig("graphs/traffic_distribution.png", dpi=300)
plt.close()

# BOXPLOT DEL VOLUMEN VEHICULAR

plt.figure(figsize=(10, 6))

sns.boxplot(x=df["Vol"])

plt.title("Dispersión del volumen de tráfico")
plt.xlabel("Vehículos por cada 15 minutos")
plt.tight_layout()

plt.savefig("graphs/traffic_boxplot.png", dpi=300)
plt.close()

# VOLUMEN PROMEDIO POR HORA

traffic_hour = df.groupby("HH")["Vol"].mean()

plt.figure(figsize=(12, 6))

plt.plot(
    traffic_hour.index,
    traffic_hour.values,
    marker="o"
)

plt.title("Volumen promedio de tráfico por hora")
plt.xlabel("Hora del día")
plt.ylabel("Promedio de vehículos por 15 minutos")
plt.xticks(range(24))
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig("graphs/traffic_by_hour.png", dpi=300)
plt.close()

print("\nVolumen promedio por hora:")
print(traffic_hour)

print("\nHora con mayor volumen promedio:")
print(traffic_hour.idxmax())

print("\nHora con menor volumen promedio:")
print(traffic_hour.idxmin())

# VOLUMEN PROMEDIO POR DISTRITO

traffic_boro = df.groupby("Boro")["Vol"].mean().sort_values(
    ascending=False
)

plt.figure(figsize=(10, 6))

traffic_boro.plot(kind="bar", color="steelblue")

plt.title("Volumen promedio de tráfico por distrito")
plt.xlabel("Distrito")
plt.ylabel("Promedio de vehículos por 15 minutos")
plt.xticks(rotation=0)
plt.tight_layout()

plt.savefig("graphs/traffic_by_borough.png", dpi=300)
plt.close()

print("\nVolumen promedio por distrito:")
print(traffic_boro)

# VOLUMEN PROMEDIO POR DIA DE LA SEMANA

df["DayOfWeek"] = df["DateTime"].dt.day_of_week

dias = [
    "Lunes",
    "Martes",
    "Miércoles",
    "Jueves",
    "Viernes",
    "Sábado",
    "Domingo"
]

traffic_day = df.groupby("DayOfWeek")["Vol"].mean().reindex(range(7))

traffic_day.index = dias

plt.figure(figsize=(10, 6))

traffic_day.plot(kind="bar", color="seagreen")

plt.title("Volumen promedio de tráfico por día de la semana")
plt.xlabel("Día de la semana")
plt.ylabel("Promedio de vehículos por 15 minutos")
plt.xticks(rotation=30)
plt.tight_layout()

plt.savefig("graphs/traffic_by_day.png", dpi=300)
plt.close()

print("\nVolumen promedio por dia:")
print(traffic_day)

print("\nDia con mayor volumen promedio:")
print(traffic_day.idxmax())

print("\nDia con menor volumen promedio:")
print(traffic_day.idxmin())

# MAPA DE CALOR DEL TRAFICO

traffic_heatmap = df.pivot_table(
    values="Vol",
    index="DayOfWeek",
    columns="HH",
    aggfunc="mean"
)

traffic_heatmap = traffic_heatmap.reindex(range(7))
traffic_heatmap.index = dias

plt.figure(figsize=(16, 7))

sns.heatmap(
    traffic_heatmap,
    cmap="YlOrRd",
    annot=True,
    fmt=".0f",
    cbar_kws={"label": "Vehículos por 15 minutos"}
)

plt.title("Volumen promedio de tráfico por día y hora")
plt.xlabel("Hora del día")
plt.ylabel("Día de la semana")
plt.tight_layout()

plt.savefig("graphs/traffic_heatmap.png", dpi=300)
plt.close()

# EVOLUCION ANUAL DEL TRAFICO

traffic_year = df.groupby("Yr")["Vol"].mean()

# Conservar los años sin registros como valores faltantes
traffic_year = traffic_year.reindex(
    range(df["Yr"].min(), df["Yr"].max() + 1)
)

plt.figure(figsize=(14, 6))

plt.plot(
    traffic_year.index,
    traffic_year.values,
    marker="o"
)

plt.title("Evolución anual del volumen promedio de tráfico")
plt.xlabel("Año")
plt.ylabel("Promedio de vehículos por 15 minutos")
plt.xticks(traffic_year.index, rotation=45)
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig("graphs/traffic_by_year.png", dpi=300)
plt.close()

print("\nVolumen promedio por año:")
print(traffic_year.round(2))

print("\nCantidad de mediciones por año:")
print(df.groupby("Yr")["Vol"].count())

print("\nTodos los gráficos generados correctamente.")