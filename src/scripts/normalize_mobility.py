"""
Script para limpiar y normalizar el dataset de movilidad urbana NYC (CMS 2024).
Fuente del dataset: https://data.cityofnewyork.us/Transportation/Citywide-Mobility-Survey-Trip-2024/wgnh-qwsg
"""

from pathlib import Path
import numpy as np
import pandas as pd

# Rutas relativas a la raíz del repositorio
RAW_PATH = Path("data/raw/Citywide_Mobility_Survey_-_Trip_2024_20261127.csv")
OUTPUT_PATH = Path("data/processed/mobility_trips.csv")

# Diccionarios de mapeo (NYC DOT CMS 2024)
FIPS_TO_BOROUGH = {
    "36061": "manhattan",
    "36047": "brooklyn",
    "36081": "queens",
    "36005": "bronx",
    "36085": "staten_island",
}

PURPOSE_CATEGORY_MAP = {
    "1": "home",
    "2": "work",
    "3": "work_related",
    "4": "school",
    "5": "school_related",
    "6": "escort",
    "7": "shopping",
    "8": "meal",
    "9": "social_recreation",
    "10": "errand",
    "11": "change_mode",
    "12": "overnight",
    "13": "other",
}

MODE_PRIORITY_DETAIL = {
    "1": "walk",
    "2": "standard_bicycle",
    "4": "other_rented_bicycle",
    "5": "other",
    "6": "household_vehicle_1",
    "7": "household_vehicle_2",
    "8": "household_vehicle_3",
    "9": "household_vehicle_4",
    "10": "household_vehicle_5",
    "16": "other_household_vehicle",
    "17": "rental_car",
    "18": "carshare",
    "21": "commuter_van",
    "22": "other_non_household_vehicle",
    "23": "local_bus",
    "24": "school_bus",
    "25": "intercity_bus",
    "26": "shuttle",
    "27": "paratransit",
    "28": "other_bus",
    "30": "subway",
    "31": "airplane_helicopter",
    "33": "work_vehicle",
    "34": "friend_relative_vehicle",
    "36": "regular_taxi",
    "39": "staten_island_railroad",
    "41": "intercity_rail",
    "42": "other_rail",
    "44": "golf_cart",
    "47": "household_motorcycle",
    "49": "uber_lyft_tnc",
    "55": "express_bus",
    "58": "commuter_rail",
    "60": "hired_car_service",
    "61": "select_bus_service",
    "63": "medical_transportation",
    "78": "other_ferry",
    "79": "vehicle_ferry",
    "80": "other_boat",
    "82": "electric_bicycle",
    "83": "e_scooter_share",
    "111": "household_moped",
    "112": "peer_to_peer_car_rental",
    "113": "other_moped",
    "114": "other_motorcycle",
    "174": "path_train",
    "175": "staten_island_ferry",
    "176": "nyc_ferry",
    "200": "ny_water_taxi",
    "201": "citi_bike_standard",
    "202": "citi_bike_electric",
    "203": "standard_cargo_bicycle",
    "204": "electric_cargo_bicycle",
    "205": "personal_e_scooter",
    "206": "other_electric_micromobility",
    "207": "other_non_electric_micromobility",
}

MODE_PRIORITY_TO_STD = {
    "1": "walking",
    "2": "bicycle", "4": "bicycle", "82": "bicycle",
    "201": "bicycle", "202": "bicycle", "203": "bicycle", "204": "bicycle",
    "6": "car", "7": "car", "8": "car", "9": "car", "10": "car",
    "16": "car", "17": "car", "18": "car", "22": "car", "33": "car", "34": "car", "112": "car",
    "47": "motorcycle", "111": "motorcycle", "113": "motorcycle", "114": "motorcycle",
    "30": "subway",
    "39": "train", "41": "train", "42": "train", "58": "train", "174": "train",
    "21": "bus", "23": "bus", "24": "bus", "25": "bus", "26": "bus",
    "27": "bus", "28": "bus", "55": "bus", "61": "bus",
    "36": "taxi", "60": "taxi",
    "49": "ride_hailing",
    "78": "ferry", "79": "ferry", "175": "ferry", "176": "ferry", "200": "ferry",
    "5": "other", "31": "other", "44": "other", "63": "other", "80": "other",
    "83": "other", "205": "other", "206": "other", "207": "other",
}

MODE_TYPE_FALLBACK_TO_STD = {
    "1": "walking",
    "2": "bicycle",
    "4": "other",
    "5": "taxi",
    "6": "ride_hailing",
    "7": "other",
    "8": "car",
    "9": "car",
    "10": "bus",
    "11": "bus",
    "12": "ferry",
    "14": "other",
}

TRANSIT_ACCESS_EGRESS_MAP = {
    "1": "walk",
    "2": "bicycle",
    "4": "micromobility",
    "5": "transfer_from_bus",
    "6": "taxi_or_ride_hailing",
    "7": "drove_parked_hh_vehicle",
    "8": "drove_parked_other_vehicle",
    "9": "dropped_off_hh_vehicle",
    "10": "dropped_off_other_vehicle",
    "11": "transfer_from_subway",
    "12": "transfer_from_ferry",
    "997": "other",
}

TRANSIT_FARE_MAP = {
    "1": "free",
    "3": "cash_or_ticket",
    "4": "dont_know",
    "6": "transfer",
    "10": "metrocard_or_smartlink",
    "11": "omny_or_contactless",
    "12": "discounted_metrocard_or_omny",
}

TRANSIT_QUALITY_FLAG_MAP = {
    "0": "no_quality_flags",
    "1": "synthetic_access_leg",
    "2": "synthetic_egress_leg",
    "3": "mode_issue",
    "4": "long_distance_mode_issue",
}


def parse_us_number(series: pd.Series) -> pd.Series:
    cleaned = series.astype("string").str.replace(",", "", regex=False).str.strip()
    return pd.to_numeric(cleaned, errors="coerce")


def to_bool_str(series: pd.Series, true_val="1", false_val="0") -> pd.Series:
    s = series.astype("string").str.strip()
    out = pd.Series(pd.NA, index=series.index, dtype="string")
    out = out.mask(s == true_val, "true")
    out = out.mask(s == false_val, "false")
    return out


def format_cms_zone(series: pd.Series) -> pd.Series:
    s = series.astype("string").str.strip()
    return s.map(lambda v: f"cms_{int(v):02d}" if pd.notna(v) and v.isdigit() else pd.NA).astype("string")


def clean_mobility_trips(raw_path: Path, output_path: Path) -> pd.DataFrame:
    df_raw = pd.read_csv(raw_path, dtype=str, low_memory=False)
    df_clean = pd.DataFrame(index=df_raw.index)

    # Identificadores y estructura del viaje
    for col in ["trip_id", "hh_id", "person_id", "day_id", "linked_trip_id"]:
        df_clean[col] = df_raw[col].astype("string").str.strip()

    df_clean["trip_num"] = pd.to_numeric(df_raw["trip_num"], errors="coerce").astype("Int64")
    df_clean["linked_trip_num"] = pd.to_numeric(df_raw["linked_trip_num"], errors="coerce").astype("Int64")
    df_clean["day_num"] = pd.to_numeric(df_raw["day_num"], errors="coerce").astype("Int64")
    df_clean["is_unlinked_trip"] = to_bool_str(df_raw["unlinked_trip"])
    df_clean["n_legs"] = pd.to_numeric(df_raw["n_legs"], errors="coerce").astype("Int64")
    df_clean["leg_num"] = pd.to_numeric(df_raw["leg_num"], errors="coerce").astype("Int64")

    # Variables temporales (America/New_York)
    dep_dt = pd.to_datetime(
        df_raw["depart_date"].str.strip() + " " +
        df_raw["depart_hour"].str.strip().str.zfill(2) + ":" +
        df_raw["depart_minute"].str.strip().str.zfill(2) + ":" +
        df_raw["depart_seconds"].str.strip().str.zfill(2),
        format="%m/%d/%Y %H:%M:%S",
        errors="raise",
    )
    arr_dt = pd.to_datetime(
        df_raw["arrive_date"].str.strip() + " " +
        df_raw["arrive_hour"].str.strip().str.zfill(2) + ":" +
        df_raw["arrive_minute"].str.strip().str.zfill(2) + ":" +
        df_raw["arrive_second"].str.strip().str.zfill(2),
        format="%m/%d/%Y %H:%M:%S",
        errors="raise",
    )

    df_clean["date"] = dep_dt.dt.strftime("%Y-%m-%d").astype("string")
    df_clean["datetime"] = dep_dt.dt.strftime("%Y-%m-%dT%H:%M:%S").astype("string")
    df_clean["year"] = dep_dt.dt.year.astype("Int64")
    df_clean["month"] = dep_dt.dt.month.astype("Int64")
    df_clean["day"] = dep_dt.dt.day.astype("Int64")
    df_clean["day_of_week"] = dep_dt.dt.isocalendar().day.astype("Int64")
    df_clean["hour"] = dep_dt.dt.hour.astype("Int64")
    df_clean["minute"] = dep_dt.dt.minute.astype("Int64")
    df_clean["is_weekend"] = pd.Series(
        np.where(df_clean["day_of_week"] >= 6, "true", "false"),
        index=df_raw.index,
        dtype="string",
    )
    df_clean["departure_time"] = dep_dt.dt.strftime("%H:%M:%S").astype("string")
    df_clean["arrival_time"] = arr_dt.dt.strftime("%H:%M:%S").astype("string")

    # Variables geográficas
    df_clean["origin_in_region"] = to_bool_str(df_raw["o_in_region"])
    df_clean["destination_in_region"] = to_bool_str(df_raw["d_in_region"])
    o_fips = df_raw["o_county"].astype("string").str.strip().replace("", pd.NA)
    d_fips = df_raw["d_county"].astype("string").str.strip().replace("", pd.NA)
    df_clean["origin_borough"] = o_fips.map(FIPS_TO_BOROUGH).astype("string")
    df_clean["destination_borough"] = d_fips.map(FIPS_TO_BOROUGH).astype("string")
    df_clean["origin_zone"] = format_cms_zone(df_raw["o_cms_zone"])
    df_clean["destination_zone"] = format_cms_zone(df_raw["d_cms_zone"])

    # Unidades métricas y ponderaciones
    distance_miles = parse_us_number(df_raw["distance_miles"])
    duration_seconds = parse_us_number(df_raw["duration_seconds"])
    dwell_mins = parse_us_number(df_raw["dwell_mins"])

    df_clean["distance_km"] = distance_miles * 1.609344
    df_clean["duration_seconds"] = duration_seconds.round().astype("Int64")
    df_clean["travel_time_min"] = duration_seconds / 60.0
    df_clean["avg_speed_kmh"] = np.where(
        df_clean["distance_km"].notna() & df_clean["travel_time_min"].notna() & (df_clean["travel_time_min"] > 0),
        df_clean["distance_km"] / (df_clean["travel_time_min"] / 60.0),
        np.nan,
    )
    df_clean["dwell_time_min"] = dwell_mins
    df_clean["survey_weight"] = parse_us_number(df_raw["trip_weight_citywide"])
    df_clean["survey_weight_zonal"] = parse_us_number(df_raw["trip_weight_zonal"])

    # Modos de transporte
    mp = df_raw["mode_priority"].astype("string").str.strip()
    mt = df_raw["mode_type"].astype("string").str.strip()
    df_clean["transport_mode"] = mp.map(MODE_PRIORITY_TO_STD).fillna(mt.map(MODE_TYPE_FALLBACK_TO_STD)).astype("string")
    df_clean["transport_mode_detail"] = mp.map(MODE_PRIORITY_DETAIL).astype("string")

    # Propósitos y acceso/egreso
    df_clean["origin_purpose"] = df_raw["o_purpose_category"].astype("string").str.strip().map(PURPOSE_CATEGORY_MAP).astype("string")
    df_clean["destination_purpose"] = df_raw["d_purpose_category"].astype("string").str.strip().map(PURPOSE_CATEGORY_MAP).astype("string")
    df_clean["transit_access_mode"] = df_raw["transit_access"].astype("string").str.strip().map(TRANSIT_ACCESS_EGRESS_MAP).astype("string")
    df_clean["transit_egress_mode"] = df_raw["transit_egress"].astype("string").str.strip().map(TRANSIT_ACCESS_EGRESS_MAP).astype("string")
    df_clean["transit_fare_payment"] = df_raw["transit_type"].astype("string").str.strip().map(TRANSIT_FARE_MAP).astype("string")

    num_trav_raw = df_raw["num_travelers"].astype("string").str.strip()
    df_clean["num_travelers"] = pd.to_numeric(num_trav_raw.mask(num_trav_raw == "995", pd.NA), errors="coerce").astype("Int64")

    # Banderas de calidad y completitud
    df_clean["is_complete_day"] = to_bool_str(df_raw["day_is_complete"])
    df_clean["is_complete_trip_survey"] = to_bool_str(df_raw["trip_survey_complete"])
    df_clean["is_added_trip"] = to_bool_str(df_raw["added_trip"])
    df_clean["is_synthetic_leg"] = pd.Series(
        np.where(df_raw["transit_quality_flag"].isin(["1", "2"]), "true", "false"),
        index=df_raw.index,
        dtype="string",
    )
    df_clean["transit_quality_flag"] = df_raw["transit_quality_flag"].astype("string").str.strip().map(TRANSIT_QUALITY_FLAG_MAP).astype("string")
    df_clean["flag_distance"] = to_bool_str(df_raw["flag_distance"])
    df_clean["flag_duration"] = to_bool_str(df_raw["flag_duration"])
    df_clean["flag_speed"] = to_bool_str(df_raw["flag_speed"])
    df_clean["flag_mode"] = to_bool_str(df_raw["flag_mode"])
    df_clean["num_flags"] = pd.to_numeric(df_raw["num_flags"], errors="coerce").astype("Int64")

    # Exportar CSV limpio
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df_clean.to_csv(output_path, index=False, encoding="utf-8", na_rep="")
    print(f"Dataset limpio guardado en {output_path} ({df_clean.shape[0]:,} filas x {df_clean.shape[1]} columnas)")
    return df_clean


if __name__ == "__main__":
    clean_mobility_trips(RAW_PATH, OUTPUT_PATH)
