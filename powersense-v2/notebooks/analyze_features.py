import pandas as pd

# Load cleaned dataset
df = pd.read_csv(
    "dataset/powersense_cleaned.csv",
    parse_dates=["timestamp"]
)

print("===== DATASET INFORMATION =====")
print("Rows:", len(df))
print("Columns:", len(df.columns))

# Select important electrical features
features = [
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3",
    "energy_kwh"
]

print("\n===== FEATURE SUMMARY =====")
print(df[features].describe())

print("\n===== CORRELATION WITH ENERGY =====")
correlation = df[features].corr()["energy_kwh"].sort_values(ascending=False)
print(correlation)

print("\n===== MINIMUM VALUES =====")
print(df[features].min())

print("\n===== MAXIMUM VALUES =====")
print(df[features].max())