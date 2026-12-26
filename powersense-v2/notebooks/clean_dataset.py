from ucimlrepo import fetch_ucirepo
import pandas as pd

# Fetch dataset
dataset = fetch_ucirepo(id=235)

# Copy dataset
df = dataset.data.features.copy()

# Electrical columns
numeric_columns = [
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3"
]

# Convert to numeric
for column in numeric_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

# Create timestamp
df["timestamp"] = pd.to_datetime(
    df["Date"] + " " + df["Time"],
    dayfirst=True,
    errors="coerce"
)

# Sort by time
df = df.sort_values("timestamp")

# Remove rows where the main power value is missing
df = df.dropna(subset=["Global_active_power"])

# Create energy consumption for each minute
df["energy_kwh"] = df["Global_active_power"] / 60

# Save cleaned dataset
output_path = "dataset/powersense_cleaned.csv"
df.to_csv(output_path, index=False)

print("===== CLEANING COMPLETE =====")
print("Rows after cleaning:", len(df))
print("Columns:", len(df.columns))
print("Saved to:", output_path)

print("\n===== FINAL COLUMNS =====")
print(df.columns.tolist())

print("\n===== REMAINING MISSING VALUES =====")
print(df.isnull().sum())

print("\n===== FIRST 5 ROWS =====")
print(df.head())