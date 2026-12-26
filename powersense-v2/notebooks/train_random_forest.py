import pandas as pd
import joblib

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# Load forecasting dataset
df = pd.read_csv(
    "dataset/forecasting_data.csv",
    parse_dates=["timestamp"]
)

# Sort by date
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

# Time-series split: 80% training, 20% testing
split_index = int(len(df) * 0.8)

X_train = X.iloc[:split_index]
X_test = X.iloc[split_index:]

y_train = y.iloc[:split_index]
y_test = y.iloc[split_index:]

print("===== DATA SPLIT =====")
print("Training rows:", len(X_train))
print("Testing rows:", len(X_test))

# Create Random Forest model
model = RandomForestRegressor(
    n_estimators=100,
    random_state=42,
    n_jobs=-1
)

# Train model
print("\nTraining Random Forest...")
model.fit(X_train, y_train)

# Make predictions
y_pred = model.predict(X_test)

# Evaluation
mae = mean_absolute_error(y_test, y_pred)
rmse = mean_squared_error(y_test, y_pred) ** 0.5
r2 = r2_score(y_test, y_pred)

print("\n===== RANDOM FOREST RESULTS =====")
print("MAE :", mae)
print("RMSE:", rmse)
print("R²  :", r2)

# Save model
model_path = "models/random_forest_forecasting.pkl"
joblib.dump(model, model_path)

print("\nModel saved to:", model_path)