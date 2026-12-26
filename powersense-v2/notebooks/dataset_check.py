from ucimlrepo import fetch_ucirepo
import pandas as pd

# Fetch UCI dataset
dataset = fetch_ucirepo(id=235)

# Get data
df = dataset.data.features.copy()

print("===== ORIGINAL SHAPE =====")
print(df.shape)

# Convert electrical columns to numeric
numeric_columns = [
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3"
]

for column in numeric_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

# Combine Date and Time
df["timestamp"] = pd.to_datetime(
    df["Date"] + " " + df["Time"],
    dayfirst=True,
    errors="coerce"
)

print("\n===== DATA TYPES AFTER CLEANING =====")
print(df.dtypes)

print("\n===== MISSING VALUES AFTER CONVERSION =====")
print(df.isnull().sum())

print("\n===== TIMESTAMP RANGE =====")
print("Start:", df["timestamp"].min())
print("End:", df["timestamp"].max())

print("\n===== CLEANED DATA SAMPLE =====")
print(df.head())