"""Part 1: validate transactions and calculate travel evidence (GMT+7)."""
import ipaddress
from pathlib import Path

import pandas as pd
from geopy.distance import geodesic


def valid_ip(value):
    try:
        ipaddress.IPv4Address(str(value))
        return True
    except ValueError:
        return False


def distance_km(lat1, lon1, lat2, lon2):
    if any(pd.isna([lat1, lon1, lat2, lon2])):
        return float("nan")
    if not (-90 <= lat1 <= 90 and -90 <= lat2 <= 90
            and -180 <= lon1 <= 180 and -180 <= lon2 <= 180):
        return float("nan")
    return geodesic((lat1, lon1), (lat2, lon2)).kilometers


def analyse(df):
    df = df.rename(columns={
        "#": "transaction_id", "Customer": "customer",
        "Time (GMT+7)": "timestamp", "Latitude": "latitude",
        "Longitude": "longitude", "IP address": "ip_address",
        "Amount (VND)": "amount_vnd",
    }).copy()

    for col in ["latitude", "longitude", "amount_vnd"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["timestamp"] = pd.to_datetime(df["timestamp"], format="%Y-%m-%d %H:%M",
                                     errors="coerce")

    # Flag invalid values; keep every transaction.
    df["valid_coordinates"] = (
        df["latitude"].between(-90, 90) & df["longitude"].between(-180, 180)
    )
    df["valid_ip"] = df["ip_address"].apply(valid_ip)
    df["valid_amount"] = df["amount_vnd"].between(0, float("inf"), inclusive="neither")
    df["valid_timestamp"] = df["timestamp"].notna()

    # Compare consecutive transactions belonging to the same customer.
    df = df.sort_values(["customer", "timestamp", "transaction_id"])
    grouped = df.loc[df["valid_timestamp"]].groupby("customer")
    df["previous_transaction_id"] = grouped["transaction_id"].shift().astype("Int64")
    previous_time = grouped["timestamp"].shift()
    df["elapsed_hours"] = (df["timestamp"] - previous_time).dt.total_seconds() / 3600

    prev_lat = grouped["latitude"].shift().reindex(df.index)
    prev_lon = grouped["longitude"].shift().reindex(df.index)
    df["distance_km"] = [
        distance_km(a, b, c, d) for a, b, c, d in
        zip(prev_lat, prev_lon, df["latitude"], df["longitude"])
    ]
    df["implied_speed_kmh"] = df["distance_km"] / df["elapsed_hours"].where(
        df["elapsed_hours"] > 0
    )
    return df.sort_values("transaction_id")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    df = analyse(pd.read_csv(root / "data/transactions.csv", thousands=","))
    for flag in ["valid_coordinates", "valid_ip", "valid_amount", "valid_timestamp"]:
        print(f"{flag} failed:", df.loc[~df[flag], "transaction_id"].tolist())

    output = root / "results/travel_evidence.csv"
    output.parent.mkdir(exist_ok=True)
    df.to_csv(output, index=False)
    print(df[["transaction_id", "customer", "previous_transaction_id", "elapsed_hours",
              "distance_km", "implied_speed_kmh"]].round(2).to_string(index=False))
    print(f"Saved: {output}")
