import pandas as pd
from pathlib import Path


def flag_device_reuse(df):
    df = df.copy()

    df["Time (GMT+7)"] = pd.to_datetime(
        df["Time (GMT+7)"], errors="coerce"
    )

    df["shared_device_flag"] = pd.NA

    for i, row in df.iterrows():

        # Skip records with missing information
        if row[["Device ID", "Customer", "Time (GMT+7)"]].isna().any():
            continue

        # Find earlier transactions from another customer
        previous = df[
            (df["Device ID"] == row["Device ID"]) &
            (df["Customer"] != row["Customer"]) &
            (df["Time (GMT+7)"] < row["Time (GMT+7)"])
        ]

        df.loc[i, "shared_device_flag"] = not previous.empty

    return df


if __name__ == "__main__":
    df = pd.read_csv("data/transactions.csv")
    result = flag_device_reuse(df)

    print(result[["#", "Customer", "Device ID", "shared_device_flag"]])