import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest
import joblib

# Load cleaned dataset
df = pd.read_csv(
    "dataset/powersense_cleaned.csv",
    parse_dates=["timestamp"]
)

# Sort by timestamp
df = df.sort_values("timestamp")

print("===== DATASET LOADED =====")
print("Rows:", len(df))
print("Columns:", len(df.columns))

print("\n===== AVAILABLE COLUMNS =====")
print(df.columns.tolist())
# Select features for anomaly detection
anomaly_features = [
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3"
]

# Create feature dataset
X = df[anomaly_features].copy()

print("\n===== ANOMALY FEATURES =====")
print(X.head())

print("\n===== FEATURE SHAPE =====")
print("Rows:", X.shape[0])
print("Columns:", X.shape[1])
# Scale the features
scaler = StandardScaler()

X_scaled = scaler.fit_transform(X)

print("\n===== FEATURE SCALING COMPLETE =====")
print("Scaled shape:", X_scaled.shape)

print("\n===== FIRST 5 SCALED ROWS =====")
print(X_scaled[:5])
# Create Isolation Forest model
model = IsolationForest(
    n_estimators=100,
    contamination=0.01,
    random_state=42,
    n_jobs=-1
)

print("\n===== TRAINING ISOLATION FOREST =====")

# Train model and predict anomalies
predictions = model.fit_predict(X_scaled)

# Convert predictions:
#  1  = normal
# -1  = anomaly
df["anomaly"] = predictions

# Count results
normal_count = (df["anomaly"] == 1).sum()
anomaly_count = (df["anomaly"] == -1).sum()

print("\n===== ANOMALY DETECTION RESULTS =====")
print("Normal records :", normal_count)
print("Anomaly records:", anomaly_count)

print("\nAnomaly percentage:",
      round((anomaly_count / len(df)) * 100, 2), "%")

# Save model and scaler
joblib.dump(
    model,
    "models/isolation_forest.pkl"
)

joblib.dump(
    scaler,
    "models/anomaly_scaler.pkl"
)

print("\nModel saved to: models/isolation_forest.pkl")
print("Scaler saved to: models/anomaly_scaler.pkl")
# Get anomaly records
anomalies = df[df["anomaly"] == -1].copy()

# Select important columns for inspection
anomaly_columns = [
    "timestamp",
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3",
    "energy_kwh",
    "anomaly"
]

anomalies = anomalies[anomaly_columns]

print("\n===== SAMPLE ANOMALIES =====")
print(anomalies.head(20))

# Save anomaly records
output_path = "dataset/detected_anomalies.csv"
anomalies.to_csv(output_path, index=False)

print("\nAnomaly records saved to:", output_path)
# Get anomaly records
anomalies = df[df["anomaly"] == -1].copy()

# Select important columns
anomaly_columns = [
    "timestamp",
    "Global_active_power",
    "Global_reactive_power",
    "Voltage",
    "Global_intensity",
    "Sub_metering_1",
    "Sub_metering_2",
    "Sub_metering_3",
    "energy_kwh",
    "anomaly"
]

anomalies = anomalies[anomaly_columns]

print("\n===== SAMPLE ANOMALIES =====")
print(anomalies.head(20).to_string(index=False))

# Save detected anomalies
output_path = "dataset/detected_anomalies.csv"
anomalies.to_csv(output_path, index=False)

print("\nAnomaly records saved to:", output_path)