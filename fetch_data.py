
from pathlib import Path

import pandas as pd
import requests

# ---- Settings: the only part you change for your own data ------------------

URL = "https://disease.sh/v3/covid-19/countries"
PARAMS = {}
RECORDS_KEY = None                # the reply is already a list of countries

RENAME = {                        # ugly column name -> short column name
    "countryInfo_iso3": "iso3",
    "countryInfo_lat": "lat",
    "countryInfo_long": "long",
}
KEEP = ["country", "continent", "iso3", "population", "cases", "todayCases",
        "deaths", "todayDeaths", "recovered", "active", "critical", "tests"]
MUST_HAVE = ["country", "cases"]  # drop any row that is empty in these columns

RAW_FILE = Path(__file__).parent / "DATA" / "raw.csv"

# ---- The functions ------------------------------------------------------------


def get_data(url, params):
    """Ask the API for data. Returns the JSON reply, or None if something went wrong."""
    try:
        response = requests.get(url, params=params, timeout=15)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as error:
        print("Could not get the data:", error)
        return None


def make_table(data, records_key):
    """Turn the JSON reply into a pandas table."""
    records = data[records_key] if records_key else data
    return pd.json_normalize(records, sep="_")


def tidy_data(df):
    """Rename, keep and clean the columns."""
    df = df.rename(columns=RENAME)
    df["continent"] = df["continent"].replace("", "Unknown").fillna("Unknown")
    df = df[KEEP]
    df = df.dropna(subset=MUST_HAVE)
    return df


def save_data(df, path):
    """Save the table as a CSV file."""
    path.parent.mkdir(exist_ok=True)
    df.to_csv(path, index=False)
    print(f"Saved {len(df)} rows to {path}")


if __name__ == "__main__":
    data = get_data(URL, PARAMS)
    if data is not None:
        table = make_table(data, RECORDS_KEY)
        table = tidy_data(table)
        print(table.head())
        save_data(table, RAW_FILE)
