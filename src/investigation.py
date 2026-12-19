"""Part 1: flag data quality issues and build transaction evidence.

Run from the repository root: python src/investigation.py
All timestamps in the source data are GMT+7.
Shared-device/IP indicators describe the entire investigation sample,
not information necessarily available when each transaction occurred.
Location lookups are manual research, not verified historical IP locations.
"""

import argparse
import ipaddress
import re
from pathlib import Path

import pandas as pd
from geopy.distance import geodesic


ROOT = Path(__file__).resolve().parents[1]


def load_data(data_dir):
    customers = pd.read_csv(data_dir / "customers.csv").rename(columns={
        "Customer": "customer", "Home": "home_city",
        "Usual device": "usual_device_id", "What we know": "case_notes",
    })
    transactions = pd.read_csv(
        data_dir / "transactions.csv", thousands=","
    ).rename(columns={
        "Customer": "customer", "Time (GMT+7)": "timestamp",
        "Amount (VND)": "amount_vnd", "Vendor": "vendor",
        "Latitude": "latitude", "Longitude": "longitude",
        "IP address": "ip_address", "Device ID": "device_id",
    })

    if customers["customer"].isna().any() or not customers["customer"].is_unique:
        raise ValueError("Customer table must have unique, non-missing customer keys.")
    if transactions["#"].isna().any() or not transactions["#"].is_unique:
        raise ValueError("Transactions must have unique, non-missing IDs.")

    # Invalid numeric values become missing for calculations; raw CSVs are unchanged.
    for column in ["latitude", "longitude", "amount_vnd"]:
        transactions[column] = pd.to_numeric(transactions[column], errors="coerce")
    transactions["timestamp"] = pd.to_datetime(
        transactions["timestamp"], format="%Y-%m-%d %H:%M", errors="coerce"
    ).dt.tz_localize("Asia/Ho_Chi_Minh")

    return customers, transactions


def is_valid_ipv4(value):
    try:
        ipaddress.IPv4Address(str(value))
        return True
    except ValueError:
        return False


def recognised_device_format(value):
    """Recognise MAC-like IDs and UUIDs; this does not authenticate a device."""
    mac = r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}"
    uuid = r"[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}"
    return bool(re.fullmatch(mac + "|" + uuid, str(value)))


def validate_transactions(transactions, customers):
    evidence = transactions.copy()
    evidence["valid_latitude"] = evidence["latitude"].between(-90, 90)
    evidence["valid_longitude"] = evidence["longitude"].between(-180, 180)
    evidence["valid_coordinates"] = (
        evidence["valid_latitude"] & evidence["valid_longitude"]
    )
    evidence["valid_ip"] = evidence["ip_address"].apply(is_valid_ipv4)
    evidence["valid_timestamp"] = evidence["timestamp"].notna()
    evidence["valid_amount"] = (
        evidence["amount_vnd"].gt(0) & evidence["amount_vnd"].lt(float("inf"))
    )
    evidence["recognised_device_format"] = evidence["device_id"].apply(
        recognised_device_format
    )
    evidence["valid_customer"] = evidence["customer"].isin(customers["customer"])
    return evidence


def calculate_distance(lat1, lon1, lat2, lon2):
    """Shortest surface distance in km; missing/invalid coordinates yield NaN."""
    if any(pd.isna([lat1, lon1, lat2, lon2])):
        return float("nan")
    if not (-90 <= lat1 <= 90 and -90 <= lat2 <= 90):
        return float("nan")
    if not (-180 <= lon1 <= 180 and -180 <= lon2 <= 180):
        return float("nan")
    return geodesic((lat1, lon1), (lat2, lon2)).kilometers


def add_travel_evidence(evidence):
    evidence = evidence.sort_values(
        ["customer", "timestamp", "#"]
    ).reset_index(drop=True)

    # Only identifiable, dated transactions can be sequenced.
    eligible = evidence["valid_customer"] & evidence["valid_timestamp"]
    grouped = evidence.loc[eligible].groupby("customer")
    for current, previous in [
        ("#", "previous_transaction_id"),
        ("timestamp", "previous_timestamp"),
        ("latitude", "previous_latitude"),
        ("longitude", "previous_longitude"),
    ]:
        evidence[previous] = grouped[current].shift(1).reindex(evidence.index)
    evidence["previous_transaction_id"] = evidence["previous_transaction_id"].astype("Int64")

    evidence["elapsed_hours"] = (
        evidence["timestamp"] - evidence["previous_timestamp"]
    ).dt.total_seconds() / 3600
    evidence["distance_km"] = evidence.apply(
        lambda row: calculate_distance(
            row["previous_latitude"], row["previous_longitude"],
            row["latitude"], row["longitude"],
        ), axis=1
    )
    # Never divide by zero or report a speed for an unknown travel interval.
    evidence["implied_speed_kmh"] = (
        evidence["distance_km"] /
        evidence["elapsed_hours"].where(evidence["elapsed_hours"] > 0)
    )
    return evidence


def add_device_and_ip_evidence(evidence, customers):
    profiles = customers.set_index("customer")
    evidence["customer_home"] = evidence["customer"].map(profiles["home_city"])
    evidence["usual_device_id"] = evidence["customer"].map(profiles["usual_device_id"])
    evidence["is_usual_device"] = (
        evidence["device_id"] == evidence["usual_device_id"]
    ).astype("boolean")
    unknown_device = (
        ~evidence["recognised_device_format"] | evidence["usual_device_id"].isna()
    )
    evidence.loc[unknown_device, "is_usual_device"] = pd.NA

    # Count distinct customer accounts, not the number of transactions.
    for column, valid, name in [
        ("device_id", "recognised_device_format", "device"),
        ("ip_address", "valid_ip", "ip"),
    ]:
        eligible = evidence[valid] & evidence["valid_customer"]
        counts = evidence.loc[eligible].groupby(column)["customer"].transform("nunique")
        count_column = f"{name}_customer_count"
        evidence[count_column] = counts.reindex(evidence.index).astype("Int64")
        evidence[f"shared_{name}"] = evidence[count_column] > 1
    return evidence


def add_location_evidence(evidence, lookup_path):
    location_columns = [
        "gps_location", "gps_country", "ip_location", "ip_country", "lookup_note"
    ]
    if lookup_path.exists():
        lookup = pd.read_csv(lookup_path)
        keys = ["#", "latitude", "longitude", "ip_address"]
        evidence = evidence.merge(
            lookup[keys + location_columns], on=keys,
            how="left", validate="one_to_one"
        )
    else:
        # Location research is optional; the required calculations still run.
        for column in location_columns:
            evidence[column] = pd.NA

    comparable = (
        evidence["valid_coordinates"] & evidence["valid_ip"] &
        evidence["gps_country"].notna() & evidence["ip_country"].notna()
    )
    evidence["country_mismatch"] = pd.Series(pd.NA, index=evidence.index, dtype="boolean")
    evidence.loc[comparable, "country_mismatch"] = (
        evidence.loc[comparable, "gps_country"] !=
        evidence.loc[comparable, "ip_country"]
    )
    return evidence


def build_evidence_table(customers, transactions, lookup_path):
    evidence = validate_transactions(transactions, customers)
    evidence = add_travel_evidence(evidence)
    evidence = add_device_and_ip_evidence(evidence, customers)
    evidence = add_location_evidence(evidence, lookup_path)
    return evidence.sort_values("#").reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "transaction_evidence.csv")
    args = parser.parse_args()

    customers, transactions = load_data(args.data_dir)
    evidence = build_evidence_table(
        customers, transactions, args.data_dir / "location_lookup.csv"
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    evidence.to_csv(args.output, index=False)

    print(f"Transactions processed: {len(evidence)}")
    for column in [
        "valid_coordinates", "valid_ip", "valid_timestamp", "valid_amount",
        "recognised_device_format", "valid_customer",
    ]:
        print(f"{column} flagged:", evidence.loc[~evidence[column], "#"].tolist())

    print("\nTravel evidence:")
    print(evidence[[
        "#", "customer", "previous_transaction_id", "elapsed_hours",
        "distance_km", "implied_speed_kmh",
    ]].round(2).to_string(index=False))
    print(f"\nEvidence exported to {args.output}")


if __name__ == "__main__":
    main()
