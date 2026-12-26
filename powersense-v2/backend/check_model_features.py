
import joblib

model_path = r"D:\PowerSense_AI\models\isolation_forest.pkl"
scaler_path = r"D:\PowerSense_AI\models\anomaly_scaler.pkl"

# Load Isolation Forest
model = joblib.load(model_path)

print("===== ISOLATION FOREST MODEL =====")
print("Model type:", type(model).__name__)
print("Number of input features:", model.n_features_in_)

if hasattr(model, "feature_names_in_"):
    print("Feature names:", list(model.feature_names_in_))
else:
    print("Feature names are not stored in the model.")

# Load anomaly scaler
scaler = joblib.load(scaler_path)

print("\n===== ANOMALY SCALER =====")
print("Scaler type:", type(scaler).__name__)

if hasattr(scaler, "n_features_in_"):
    print("Scaler input features:", scaler.n_features_in_)

if hasattr(scaler, "feature_names_in_"):
    print("Scaler feature names:", list(scaler.feature_names_in_))
