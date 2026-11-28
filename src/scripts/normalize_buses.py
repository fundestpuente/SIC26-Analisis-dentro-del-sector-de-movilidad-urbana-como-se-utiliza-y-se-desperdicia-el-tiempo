"""

Este es el script para normalizar los datos de dataset de buses
Fuente del dataset: https://data.ny.gov/Transportation/MTA-Bus-Route-Segment-Speeds-2023-2024/58t6-89vi/about_data

"""

# Importamos pandas
import pandas as pd

#Inspección del contenido del CSV
dataset = pd.read_csv("data/raw/mta_bus_2023_2024.csv")

# print("Información")
# print(dataset.info())

# Obtener los ID de los campos vacias
id_nulos = dataset.loc[dataset["Timepoint Stop Name"].isnull(), "Timepoint Stop ID"]
id_unicos = id_nulos.unique()

# Evaluar la cantidad de datos faltantes
total_registros = len(dataset)
registros_afectados = len(id_nulos)
porcentaje = (registros_afectados / total_registros) * 100
print("Porcentaje:", porcentaje)
print("\nInformación parada final:")
paradas_destino = dataset.loc[dataset["Timepoint Stop ID"].isin(id_unicos)]