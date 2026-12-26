from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import MongoClient
from dotenv import load_dotenv
from pathlib import Path
import pandas as pd
import joblib
import os
import traceback

# PowerSense AI configuration
app = Flask(__name__)
CORS(app)

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
DATASET_DIR = PROJECT_DIR / "dataset"
MODEL_DIR = PROJECT_DIR / "models"

load_dotenv(BASE_DIR / ".env")
load_dotenv(PROJECT_DIR / ".env")

mongo_uri = os.getenv("MONGO_URI")
db_name = os.getenv("MONGO_DB_NAME")

mongo_client = None
db = None
readings_collection = None
settings_collection = None
mongodb_error = None

DEFAULT_SETTINGS = {
    "anomaly_alerts": True,
    "over_current_alerts": True,
    "high_energy_alerts": True,
    "forecast_alerts": True,
    "current_threshold": 10.0,
    "high_energy_threshold": 40.0,
    "forecast_threshold": 40.0,
}

local_settings = DEFAULT_SETTINGS.copy()


def connect_mongodb():
    global mongo_client, db, readings_collection
    global settings_collection, mongodb_error

    if not mongo_uri or not db_name:
        mongodb_error = (
            "MONGO_URI or MONGO_DB_NAME is missing from .env"
        )
        print("MongoDB unavailable:", mongodb_error)
        return

    client = None

    try:
        client = MongoClient(
            mongo_uri,
            serverSelectionTimeoutMS=4000
        )
        client.admin.command("ping")

        mongo_client = client
        db = client[db_name]
        readings_collection = db["readings"]
        settings_collection = db["alert_settings"]
        mongodb_error = None

        print("MongoDB connected successfully")

    except Exception as exc:
        mongodb_error = str(exc)
        print("MongoDB unavailable; CSV fallback enabled:", exc)

        if client is not None:
            client.close()

        mongo_client = None
        db = None
        readings_collection = None
        settings_collection = None


connect_mongodb()


def read_csv(filename, parse_timestamp=False):
    path = DATASET_DIR / filename
    kwargs = {}

    if parse_timestamp:
        kwargs["parse_dates"] = ["timestamp"]

    return pd.read_csv(path, **kwargs)


def json_error(message, exc=None, status_code=500):
    if exc is not None:
        print(f"{message}: {exc}")

    return jsonify({
        "status": "error",
        "message": message
    }), status_code


def get_latest_csv_reading():
    df = read_csv(
        "powersense_cleaned.csv",
        parse_timestamp=True
    ).sort_values("timestamp")

    if df.empty:
        raise ValueError("The electricity dataset is empty")

    return df.iloc[-1]


def get_forecast_prediction():
    df = read_csv(
        "forecasting_data.csv",
        parse_timestamp=True
    ).sort_values("timestamp")

    if df.empty:
        raise ValueError("The forecasting dataset is empty")

    features = [
        "day_of_week",
        "month",
        "day_of_year",
        "energy_lag_1",
        "energy_lag_2",
        "energy_lag_7",
        "rolling_mean_7",
    ]

    model = joblib.load(
        MODEL_DIR / "random_forest_forecasting.pkl"
    )

    return float(
        model.predict(pd.DataFrame([df.iloc[-1][features]]))[0]
    )


def get_anomaly_result():
    df = read_csv(
        "powersense_cleaned.csv",
        parse_timestamp=True
    ).sort_values("timestamp")

    if df.empty:
        raise ValueError("The electricity dataset is empty")

    features = [
        "Global_active_power",
        "Global_reactive_power",
        "Voltage",
        "Global_intensity",
        "Sub_metering_1",
        "Sub_metering_2",
        "Sub_metering_3",
    ]

    X = pd.DataFrame([df.iloc[-1][features]])

    scaler = joblib.load(MODEL_DIR / "anomaly_scaler.pkl")
    model = joblib.load(MODEL_DIR / "isolation_forest.pkl")

    detected = model.predict(scaler.transform(X))[0] == -1

    return (
        bool(detected),
        "Unusual consumption pattern detected"
        if detected else "Normal consumption pattern"
    )


def get_settings():
    if settings_collection is not None:
        try:
            settings = settings_collection.find_one(
                {"type": "alert_settings"},
                {"_id": 0}
            )

            if settings:
                settings.pop("type", None)
                return {**DEFAULT_SETTINGS, **settings}

        except Exception as exc:
            print("Using local alert settings:", exc)

    return local_settings.copy()


def save_settings(updates):
    local_settings.update(updates)

    if settings_collection is not None:
        settings_collection.update_one(
            {"type": "alert_settings"},
            {"$set": {**updates, "type": "alert_settings"}},
            upsert=True
        )

        saved = settings_collection.find_one(
            {"type": "alert_settings"},
            {"_id": 0}
        )

        if saved:
            saved.pop("type", None)
            return {**DEFAULT_SETTINGS, **saved}

    return local_settings.copy()
# ============================================================
# Health and MongoDB status
# ============================================================

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "success",
        "message": "PowerSense AI backend is running",
        "mongodb": (
            "connected" if mongo_client is not None
            else "disconnected"
        ),
    })


@app.route("/api/mongodb-status", methods=["GET"])
def mongodb_status():
    if mongo_client is None or readings_collection is None:
        return jsonify({
            "status": "error",
            "mongodb": "disconnected",
            "message": mongodb_error or "MongoDB is not connected",
        }), 503

    try:
        mongo_client.admin.command("ping")
        count = readings_collection.count_documents({})

        return jsonify({
            "status": "success",
            "mongodb": "connected",
            "database": db_name,
            "collection": "readings",
            "reading_count": count,
        })

    except Exception as exc:
        return json_error("MongoDB is disconnected", exc, 503)


# ============================================================
# Forecast and anomaly APIs
# ============================================================

@app.route("/api/forecast", methods=["GET"])
def forecast():
    try:
        return jsonify({
            "status": "success",
            "predicted_energy_kwh": round(
                get_forecast_prediction(), 2
            ),
            "source": "historical_dataset_and_trained_model",
        })

    except Exception as exc:
        return json_error(
            "Unable to generate energy forecast", exc
        )


@app.route("/api/anomaly", methods=["GET"])
def anomaly():
    try:
        detected, message = get_anomaly_result()

        return jsonify({
            "status": "success",
            "anomaly": detected,
            "message": message,
            "source": "historical_dataset_and_trained_model",
        })

    except Exception as exc:
        return json_error(
            "Unable to perform anomaly detection", exc
        )


# ============================================================
# History and dashboard
# ============================================================

@app.route("/api/history", methods=["GET"])
def history():
    if readings_collection is not None:
        try:
            mongo_data = list(
                readings_collection.find({}, {"_id": 0})
                .sort("timestamp", -1)
                .limit(20)
            )

            if mongo_data:
                for item in mongo_data:
                    ts = item.get("timestamp")

                    if hasattr(ts, "strftime"):
                        item["timestamp"] = ts.strftime(
                            "%Y-%m-%d %H:%M:%S"
                        )

                return jsonify({
                    "status": "success",
                    "source": "mongodb",
                    "data": mongo_data,
                })

        except Exception as exc:
            print(
                "MongoDB history error; using CSV:",
                exc
            )

    try:
        df = read_csv(
            "powersense_cleaned.csv",
            parse_timestamp=True
        ).sort_values("timestamp")

        cols = [
            "timestamp",
            "Voltage",
            "Global_intensity",
            "Global_active_power",
            "energy_kwh",
        ]

        data = df[cols].tail(20).copy()

        data["timestamp"] = data["timestamp"].dt.strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        return jsonify({
            "status": "success",
            "source": "csv",
            "data": data.to_dict(orient="records"),
        })

    except Exception as exc:
        return json_error(
            "Unable to load electricity history", exc
        )


@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    try:
        latest = None
        source = "csv"

        if readings_collection is not None:
            try:
                latest = readings_collection.find_one(
                    {},
                    {"_id": 0},
                    sort=[("timestamp", -1)]
                )

                if latest:
                    source = "mongodb"

            except Exception as exc:
                print(
                    "MongoDB dashboard lookup failed; "
                    "using CSV:",
                    exc
                )

        if latest is None:
            latest = get_latest_csv_reading()

        predicted_energy = get_forecast_prediction()
        anomaly_detected, anomaly_message = (
            get_anomaly_result()
        )

        if isinstance(latest, dict):
            timestamp = latest.get("timestamp")
        else:
            timestamp = latest["timestamp"]

        if hasattr(timestamp, "strftime"):
            timestamp = timestamp.strftime(
                "%Y-%m-%d %H:%M:%S"
            )

        def number(row, key):
            return round(float(row[key]), 5)

        return jsonify({
            "status": "success",
            "latest_reading": {
                "timestamp": str(timestamp),
                "voltage": number(latest, "Voltage"),
                "current": number(
                    latest, "Global_intensity"
                ),
                "active_power": number(
                    latest, "Global_active_power"
                ),
                "energy_kwh": number(
                    latest, "energy_kwh"
                ),
            },
            "forecast": {
                "predicted_energy_kwh": round(
                    predicted_energy, 2
                )
            },
            "anomaly": {
                "detected": anomaly_detected,
                "message": anomaly_message,
            },
            "reading_source": source,
            "model_source": (
                "historical_dataset_and_trained_models"
            ),
        })

    except Exception as exc:
        traceback.print_exc()
        return json_error(
            "Unable to load dashboard data", exc
        )
        # ============================================================
# Usage data for weekly and monthly charts
# ============================================================


@app.route("/api/usage", methods=["GET"])
def usage():
    period = request.args.get("period", "week").lower()

    if period not in ("week", "month"):
        return json_error(
            "Period must be 'week' or 'month'",
            status_code=400
        )

    try:
        path = DATASET_DIR / "powersense_cleaned.csv"

        required_columns = ["timestamp", "energy_kwh"]
        chunksize = 100_000
        totals = {}
        counts = {}

        for chunk in pd.read_csv(
            path,
            usecols=required_columns,
            chunksize=chunksize
        ):
            chunk["timestamp"] = pd.to_datetime(
                chunk["timestamp"], errors="coerce"
            )
            chunk["energy_kwh"] = pd.to_numeric(
                chunk["energy_kwh"], errors="coerce"
            )

            chunk = chunk.dropna(
                subset=["timestamp", "energy_kwh"]
            )

            if period == "week":
                chunk["period"] = chunk["timestamp"].dt.dayofweek
            else:
                chunk["period"] = chunk["timestamp"].dt.strftime("%Y-%m")

            grouped = chunk.groupby("period")["energy_kwh"].agg(
                ["sum", "count"]
            )

            for label, row in grouped.iterrows():
                key = int(label) if period == "week" else str(label)
                totals[key] = totals.get(key, 0.0) + float(row["sum"])
                counts[key] = counts.get(key, 0) + int(row["count"])

        if period == "week":
            order = [
                (0, "Mon"), (1, "Tue"), (2, "Wed"),
                (3, "Thu"), (4, "Fri"), (5, "Sat"),
                (6, "Sun")
            ]
            data = [
                {
                    "period": label,
                    "energy_kwh": round(totals[key] / counts[key], 3)
                }
                for key, label in order
                if counts.get(key, 0) > 0
            ]
        else:
            data = [
                {
                    "period": key,
                    "energy_kwh": round(totals[key] / counts[key], 3)
                }
                for key in sorted(totals)[-12:]
                if counts.get(key, 0) > 0
            ]

        return jsonify({
            "status": "success",
            "period": period,
            "source": "csv",
            "data": data
        })

    except Exception as exc:
        traceback.print_exc()
        return json_error("Unable to load usage data", exc)


                         # ============================================================
# Forecast history
# ============================================================

@app.route("/api/forecast-history", methods=["GET"])
def forecast_history():
    try:
        df = read_csv(
            "forecasting_data.csv",
            parse_timestamp=True
        ).sort_values("timestamp")

        features = [
            "day_of_week",
            "month",
            "day_of_year",
            "energy_lag_1",
            "energy_lag_2",
            "energy_lag_7",
            "rolling_mean_7",
        ]

        required = features + ["timestamp", "energy_kwh"]
        missing = [col for col in required if col not in df.columns]

        if missing:
            raise ValueError(
                "Missing columns: " + ", ".join(missing)
            )

        # Use the final 20% of the dataset for comparison
        split = int(len(df) * 0.8)
        test_data = df.iloc[split:].copy()

        if test_data.empty:
            raise ValueError("Not enough data for comparison")

        model = joblib.load(
            MODEL_DIR / "random_forest_forecasting.pkl"
        )

        predictions = model.predict(test_data[features])
        test_data["predicted_energy_kwh"] = predictions

        # Display the latest 30 test records
        test_data = test_data.tail(30)

        data = []
        for _, row in test_data.iterrows():
            data.append({
                "timestamp": row["timestamp"].strftime("%Y-%m-%d"),
                "actual_energy_kwh": round(
                    float(row["energy_kwh"]), 3
                ),
                "predicted_energy_kwh": round(
                    float(row["predicted_energy_kwh"]), 3
                ),
            })

        return jsonify({
            "status": "success",
            "source": "trained_model",
            "data": data
        })

    except Exception as exc:
        return json_error("Unable to load forecast history", exc)


# ============================================================
# Anomaly history
# ============================================================

@app.route("/api/anomaly-history", methods=["GET"])
def anomaly_history():
    try:
        path = DATASET_DIR / "daily_anomaly_summary.csv"

        if not path.exists():
            return jsonify({
                "status": "success",
                "source": "csv",
                "data": [],
                "message": (
                    "Daily anomaly summary file was not found"
                ),
            })

        df = pd.read_csv(path)

        return jsonify({
            "status": "success",
            "source": "csv",
            "data": df.tail(30).to_dict(
                orient="records"
            ),
        })

    except Exception as exc:
        return json_error(
            "Unable to load anomaly history", exc
        )

           
 # ============================================================
# Add a new electricity reading
# ============================================================

@app.route("/api/readings", methods=["POST"])
def add_reading():
    if readings_collection is None:
        return json_error(
            "MongoDB is unavailable. Cannot save a new reading.",
            status_code=503
        )

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return json_error(
            "Send the reading as a JSON object",
            status_code=400
        )

    required_fields = [
        "Voltage",
        "Global_intensity",
        "Global_active_power",
        "energy_kwh",
    ]

    missing = [
        field for field in required_fields
        if field not in data
    ]

    if missing:
        return json_error(
            "Missing required fields: " + ", ".join(missing),
            status_code=400
        )

    try:
        from datetime import datetime

        reading = data.copy()
        reading.setdefault("timestamp", datetime.utcnow())

        readings_collection.insert_one(reading)

        return jsonify({
            "status": "success",
            "message": "Reading saved successfully",
        }), 201

    except Exception as exc:
        return json_error(
            "Unable to save reading", exc
        )


# ============================================================
# Alert settings
# ============================================================

@app.route("/api/alert-settings", methods=["GET"])
def get_alert_settings():
    try:
        return jsonify({
            "status": "success",
            "settings": get_settings(),
        })

    except Exception as exc:
        return json_error(
            "Unable to load alert settings", exc
        )


@app.route("/api/alert-settings", methods=["PUT"])
def update_alert_settings():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return json_error(
            "Provide alert settings as a JSON object",
            status_code=400
        )

    allowed = set(DEFAULT_SETTINGS.keys())
    updates = {
        key: value
        for key, value in data.items()
        if key in allowed
    }

    if not updates:
        return json_error(
            "No recognized settings were provided",
            status_code=400
        )

    boolean_fields = [
        "anomaly_alerts",
        "over_current_alerts",
        "high_energy_alerts",
        "forecast_alerts",
    ]

    numeric_fields = [
        "current_threshold",
        "high_energy_threshold",
        "forecast_threshold",
    ]

    for field in boolean_fields:
        if field in updates and not isinstance(
            updates[field], bool
        ):
            return json_error(
                f"{field} must be true or false",
                status_code=400
            )

    for field in numeric_fields:
        if field in updates:
            try:
                value = float(updates[field])

                if value <= 0:
                    raise ValueError()

                updates[field] = value

            except (TypeError, ValueError):
                return json_error(
                    f"{field} must be a positive number",
                    status_code=400
                )

    try:
        settings = save_settings(updates)

        return jsonify({
            "status": "success",
            "message": "Alert settings updated",
            "settings": settings,
        })

    except Exception as exc:
        return json_error(
            "Unable to save alert settings", exc
        )


# ============================================================
# Alerts
# ============================================================

@app.route("/api/alerts", methods=["GET"])
def alerts():
    try:
        settings = get_settings()
        results = []

        try:
            latest = get_latest_csv_reading()

            current = float(latest["Global_intensity"])

            if (
                settings["over_current_alerts"]
                and current > settings["current_threshold"]
            ):
                results.append({
                    "type": "over_current",
                    "message": (
                        f"Current is {current:.2f} A, above "
                        f"the configured threshold of "
                        f"{settings['current_threshold']} A"
                    ),
                })

            energy = float(latest["energy_kwh"])

            if (
                settings["high_energy_alerts"]
                and energy > settings["high_energy_threshold"]
            ):
                results.append({
                    "type": "high_energy",
                    "message": (
                        f"Energy usage is {energy:.2f} kWh, "
                        "above the configured threshold"
                    ),
                })

        except Exception as exc:
            print("Reading alert check failed:", exc)

        try:
            if settings["anomaly_alerts"]:
                detected, message = get_anomaly_result()

                if detected:
                    results.append({
                        "type": "anomaly",
                        "message": message,
                    })

        except Exception as exc:
            print("Anomaly alert check failed:", exc)

        try:
            if settings["forecast_alerts"]:
                prediction = get_forecast_prediction()

                if prediction > settings["forecast_threshold"]:
                    results.append({
                        "type": "forecast",
                        "message": (
                            f"Predicted energy usage is "
                            f"{prediction:.2f} kWh, above "
                            "the configured threshold"
                        ),
                    })

        except Exception as exc:
            print("Forecast alert check failed:", exc)

        return jsonify({
            "status": "success",
            "count": len(results),
            "alerts": results,
            "source": "historical_dataset_and_models",
        })

    except Exception as exc:
        return json_error(
            "Unable to load alerts", exc
        )


# ============================================================
# Run the Flask server
# ============================================================

if __name__ == "__main__":
    print("=" * 55)
    print("PowerSense AI backend")
    print("URL: http://127.0.0.1:5000")
    print("Health: http://127.0.0.1:5000/api/health")
    print("=" * 55)

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )

            