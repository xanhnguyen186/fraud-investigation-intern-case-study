"""Validate GPS and IPv4 values and calculate travel between transactions (GMT+7)."""
from ipaddress import IPv4Address
from pathlib import Path

import pandas as pd
from geopy.distance import geodesic


def valid_ip(value):
    try:
        IPv4Address(str(value).strip())
        return True
    except ValueError:
        return False


def analyse(transactions):
    df = transactions.rename(columns={
        "#": "transaction_id", "Customer": "customer", "Time (GMT+7)": "timestamp",
        "Latitude": "lat", "Longitude": "lon", "IP address": "ip"
    })
    for col in ["lat", "lon"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["valid_latitude"] = df.lat.between(-90, 90)
    df["valid_longitude"] = df.lon.between(-180, 180)
    df["valid_coordinates"] = df.valid_latitude & df.valid_longitude
    df["valid_ip"] = df.ip.apply(valid_ip)

    df["timestamp"] = pd.to_datetime(df.timestamp, format="%Y-%m-%d %H:%M", errors="coerce")
    df = df.sort_values(["customer", "timestamp", "transaction_id"]).reset_index(drop=True)
    previous = df.dropna(subset=["timestamp"]).groupby("customer").shift()
    df["previous_transaction_id"] = previous.transaction_id.convert_dtypes()
    df["elapsed_hours"] = (df.timestamp - previous.timestamp).dt.total_seconds() / 3600

    # Keep invalid locations in sequence so we never skip over a transaction.
    df["distance_km"] = float("nan")
    valid_pair = df.valid_coordinates & previous.valid_coordinates.eq(True)
    for i in df.index[valid_pair]:
        start = (previous.at[i, "lat"], previous.at[i, "lon"])
        end = (df.at[i, "lat"], df.at[i, "lon"])
        df.at[i, "distance_km"] = geodesic(start, end).km

    df["implied_speed_kmh"] = df.distance_km / df.elapsed_hours.where(df.elapsed_hours > 0)
    return df.sort_values("transaction_id")


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "data" / "transactions.csv"
    df = analyse(pd.read_csv(path))
    print(f"Validation complete. Checked {len(df)} transactions.")
    print("Invalid latitude:", df.loc[~df.valid_latitude, "transaction_id"].tolist() or "None")
    print("Invalid longitude:", df.loc[~df.valid_longitude, "transaction_id"].tolist() or "None")
    print("Invalid IP address:", df.loc[~df.valid_ip, "transaction_id"].tolist() or "None")

    print("\nTravel evidence")
    columns = ["transaction_id", "customer", "previous_transaction_id",
               "elapsed_hours", "distance_km", "implied_speed_kmh"]
    print(df[columns].round(2).to_string(index=False, na_rep="-"))
