import pandas as pd
import matplotlib.pyplot as plt
import joblib

# Load forecasting dataset
df = pd.read_csv(
    "dataset/forecasting_data.csv",
    parse_dates=["timestamp"]
)

df = df.sort_values("timestamp")

# Features
features = [
    "day_of_week",
    "month",
    "day_of_year",
    "energy_lag_1",
    "energy_lag_2",
    "energy_lag_7",
    "rolling_mean_7"
]

target = "energy_kwh"

X = df[features]
y = df[target]

# Same 80/20 time-series split
split_index = int(len(df) * 0.8)

X_test = X.iloc[split_index:]
y_test = y.iloc[split_index:]

# Load trained Random Forest
model = joblib.load(
    "models/random_forest_forecasting.pkl"
)

# Predict
y_pred = model.predict(X_test)

# Create comparison dataframe
results = pd.DataFrame({
    "timestamp": df["timestamp"].iloc[split_index:],
    "actual": y_test.values,
    "predicted": y_pred
})

print("===== PREDICTION SAMPLE =====")
print(results.head(10))

# Plot actual vs predicted
plt.figure(figsize=(14, 6))

plt.plot(
    results["timestamp"],
    results["actual"],
    label="Actual"
)

plt.plot(
    results["timestamp"],
    results["predicted"],
    label="Predicted"
)

plt.title("Actual vs Predicted Daily Energy Consumption")
plt.xlabel("Date")
plt.ylabel("Energy Consumption (kWh)")
plt.legend()
plt.grid(True)
plt.tight_layout()
plt.savefig("actual_vs_predicted.png", dpi=300, bbox_inches="tight")

plt.show()