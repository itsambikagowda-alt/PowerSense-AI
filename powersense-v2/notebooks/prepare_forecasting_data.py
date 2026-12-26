import pandas as pd

# Load cleaned dataset
df = pd.read_csv(
    "dataset/powersense_cleaned.csv",
    parse_dates=["timestamp"]
)

# Set timestamp as index
df = df.set_index("timestamp")

# Calculate daily energy consumption
daily = df["energy_kwh"].resample("D").sum().to_frame()

# Create calendar features
daily["day_of_week"] = daily.index.dayofweek
daily["month"] = daily.index.month
daily["day_of_year"] = daily.index.dayofyear

# Create lag features
daily["energy_lag_1"] = daily["energy_kwh"].shift(1)
daily["energy_lag_2"] = daily["energy_kwh"].shift(2)
daily["energy_lag_7"] = daily["energy_kwh"].shift(7)

# Create rolling average
daily["rolling_mean_7"] = (
    daily["energy_kwh"]
    .shift(1)
    .rolling(window=7)
    .mean()
)

# Remove rows with missing lag values
daily = daily.dropna()

# Save forecasting dataset
output_path = "dataset/forecasting_data.csv"
daily.to_csv(output_path)

print("===== FORECASTING DATA PREPARED =====")
print("Rows:", len(daily))
print("Columns:", len(daily.columns))

print("\n===== COLUMNS =====")
print(daily.columns.tolist())

print("\n===== FIRST 10 ROWS =====")
print(daily.head(10))

print("\nSaved to:", output_path)