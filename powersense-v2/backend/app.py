
import os
import re
import secrets
import smtplib
from email.message import EmailMessage
import jwt
import traceback
import random
import threading
import time
try:
    import certifi
except ImportError:
    certifi = None
from datetime import datetime, timezone, timedelta
from pathlib import Path
from functools import wraps
from flask import Flask, jsonify, request, session
from werkzeug.security import generate_password_hash, check_password_hash
import joblib
import pandas as pd
from dotenv import load_dotenv

from flask_cors import CORS
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError

# ============================================================
# PowerSense AI configuration
# ============================================================

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.getenv("FLASK_SECRET_KEY") or os.urandom(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,  # Local development only
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
)
CORS(
    app,
    resources={
        r"/api/*": {
            "origins": [
                "http://127.0.0.1:5500",
                "http://localhost:5500",
                "http://10.23.35.167:5500",
                "http://localhost:8081",
                "http://127.0.0.1:8081",
            ]
        }
    },
    supports_credentials=True,
    allow_headers=["Content-Type", "Authorization"],
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
)

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
DATASET_DIR = PROJECT_DIR / "dataset"
MODEL_DIR = PROJECT_DIR / "models"

load_dotenv(BASE_DIR / ".env")
load_dotenv(PROJECT_DIR / ".env")
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY") or app.config["SECRET_KEY"]

DEMO_EMAIL = os.getenv("DEMO_EMAIL", "demo@powersense.ai")
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "PowerSense2026!")

DEFAULT_SETTINGS = {
    "anomaly_alerts": True,
    "over_current_alerts": True,
    "high_energy_alerts": True,
    "forecast_alerts": True,
    "current_threshold": 10.0,
    "high_energy_threshold": 40.0,
    "forecast_threshold": 40.0,
}

local_settings_by_user = {}
local_appliance_states_by_user = {}

mongo_client = None
db = None
readings_collection = None
settings_collection = None
alerts_collection = None
appliance_readings_collection = None
appliance_states_collection = None
users_collection = None
mongodb_error = None
_mongo_lock = threading.Lock()
_last_mongo_retry_ts = 0.0
MONGO_RETRY_COOLDOWN_SECONDS = 15.0
# ============================================================
# Mobile JWT Authentication Configuration
# ============================================================

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY:
    raise RuntimeError("JWT_SECRET_KEY is missing from .env")

JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 24

# ============================================================
# MongoDB connection (CSV fallback remains available)
# ============================================================

def _reset_mongo_globals(error_msg=None):
    global mongo_client, db, readings_collection
    global settings_collection, alerts_collection, appliance_readings_collection
    global appliance_states_collection, users_collection, mongodb_error
    if mongo_client is not None:
        try:
            mongo_client.close()
        except Exception:
            pass
    mongo_client = None
    db = None
    readings_collection = None
    settings_collection = None
    alerts_collection = None
    appliance_readings_collection = None
    appliance_states_collection = None
    users_collection = None
    if error_msg is not None:
        mongodb_error = error_msg


def connect_mongodb():
    global mongo_client, db, readings_collection
    global settings_collection, alerts_collection, appliance_readings_collection
    global appliance_states_collection
    global users_collection, mongodb_error, _last_mongo_retry_ts

    uri = os.getenv("MONGO_URI")
    db_name = os.getenv("MONGO_DB_NAME")

    if not uri or not db_name:
        mongodb_error = "MONGO_URI or MONGO_DB_NAME is missing from .env"
        print("MongoDB unavailable:", mongodb_error)
        return False

    with _mongo_lock:
        _last_mongo_retry_ts = time.monotonic()
        client = None
        try:
            client_kwargs = {
                "serverSelectionTimeoutMS": 10000,
                "connectTimeoutMS": 10000,
                "socketTimeoutMS": 30000,
                "maxIdleTimeMS": 45000,
                "retryReads": True,
                "retryWrites": True,
            }
            if certifi is not None and ("mongodb+srv" in uri.lower() or "tls=true" in uri.lower()):
                client_kwargs["tls"] = True
                client_kwargs["tlsCAFile"] = certifi.where()

            client = MongoClient(uri, **client_kwargs)
            client.admin.command("ping")

            mongo_client = client
            db = client[db_name]
            readings_collection = db["readings"]
            settings_collection = db["alert_settings"]
            alerts_collection = db["alerts"]
            appliance_readings_collection = db["appliance_readings"]
            appliance_readings_collection.create_index([("user_id", 1), ("timestamp", -1)])
            appliance_states_collection = db["appliance_states"]
            appliance_states_collection.create_index([("user_id", 1), ("appliance_id", 1)], unique=True)
            users_collection = db["users"]
            users_collection.create_index("email", unique=True)
            mongodb_error = None

            print("MongoDB connected successfully.")
            return True

        except Exception as exc:
            mongodb_error = str(exc)
            print("MongoDB unavailable; CSV fallback enabled:", exc)

            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass

            _reset_mongo_globals(mongodb_error)
            return False


def ensure_mongodb_connected(force=False):
    if mongo_client is not None and readings_collection is not None and not force:
        return True
    if not force and (time.monotonic() - _last_mongo_retry_ts) < MONGO_RETRY_COOLDOWN_SECONDS:
        return False
    return connect_mongodb()
print("Mongo URI loaded:", os.getenv("MONGO_URI", "").split("@")[-1])
print("Mongo DB name:", os.getenv("MONGO_DB_NAME"))

connect_mongodb()


# ============================================================
# Shared helpers
# ============================================================

def json_error(message, exc=None, status_code=500):
    if exc is not None:
        print(f"{message}: {exc}")

    return jsonify({
        "status": "error",
        "message": message,
    }), status_code
# ============================================================
# Mobile JWT Token Helpers
# ============================================================

def create_mobile_token(user_id):
    now = datetime.now(timezone.utc)

    payload = {
        "user_id": str(user_id),
        "iat": now,
        "exp": now + timedelta(hours=JWT_EXPIRY_HOURS),
        "type": "access",
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def get_mobile_token_user_id():
    auth_header = request.headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ", 1)[1].strip()

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )

        if payload.get("type") != "access":
            return None

        return str(payload.get("user_id"))

    except jwt.InvalidTokenError:
        return None   

def authenticated_user_id():
    """Identify the current user through web session or mobile JWT."""

    # 1. Existing web session authentication
    user_id = session.get("user_id")
    if user_id:
        return str(user_id)

    # 2. Mobile Bearer token authentication
    return get_mobile_token_user_id()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not authenticated_user_id():
            return json_error(
                "Please sign in to continue.",
                status_code=401,
            )

        return view(*args, **kwargs)

    wrapped.__name__ = view.__name__
    return wrapped
_CSV_CACHE = {}
_MODEL_CACHE = {}


def load_cached_model(filename):
    path = MODEL_DIR / filename
    if filename not in _MODEL_CACHE:
        _MODEL_CACHE[filename] = joblib.load(path)
    return _MODEL_CACHE[filename]


def read_csv(filename, parse_timestamp=False):
    path = DATASET_DIR / filename

    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    mtime = path.stat().st_mtime
    cache_key = (filename, parse_timestamp)
    cached = _CSV_CACHE.get(cache_key)
    if cached is not None and cached[0] == mtime:
        return cached[1].copy()

    kwargs = {}
    if parse_timestamp:
        kwargs["parse_dates"] = ["timestamp"]

    df = pd.read_csv(path, **kwargs)
    _CSV_CACHE[cache_key] = (mtime, df)
    return df.copy()


def get_latest_csv_reading():
    df = read_csv(
        "powersense_cleaned.csv",
        parse_timestamp=True,
    ).sort_values("timestamp")

    if df.empty:
        raise ValueError("The electricity dataset is empty.")

    return df.iloc[-1]


def build_simulated_meter_reading(user_id):
    """Synthesize a realistic meter reading from the user's active simulated appliances."""
    appliances = get_appliance_summary(user_id)
    total_watts = sum(float(a.get("power_watts", 0.0)) for a in appliances)
    voltage = round(random.uniform(228.5, 232.5), 1)
    active_power_kw = round(total_watts / 1000.0, 4)
    current_amp = round(total_watts / voltage, 2) if voltage > 0 else 0.0

    # Sum accumulated simulated energy_kwh for this user if available in MongoDB
    energy_kwh = round(active_power_kw * 1.0, 4)
    if appliance_readings_collection is not None and user_id:
        try:
            pipeline = [
                {"$match": {"user_id": str(user_id)}},
                {"$group": {"_id": None, "total_kwh": {"$sum": "$energy_kwh"}}},
            ]
            agg = list(appliance_readings_collection.aggregate(pipeline))
            if agg and agg[0].get("total_kwh") is not None:
                energy_kwh = round(float(agg[0]["total_kwh"]), 4)
        except PyMongoError:
            pass

    return {
        "timestamp": datetime.now(timezone.utc),
        "Voltage": voltage,
        "Global_intensity": current_amp,
        "Global_active_power": active_power_kw,
        "Global_reactive_power": round(active_power_kw * 0.12, 4),
        "Sub_metering_1": 0.0,
        "Sub_metering_2": 0.0,
        "Sub_metering_3": round(total_watts * 0.05, 2),
        "energy_kwh": energy_kwh,
    }


def get_latest_reading(user_id=None):
    """Get this user's latest reading, with demo CSV or simulated-appliance fallback."""
    ensure_mongodb_connected()

    if readings_collection is not None and user_id:
        try:
            reading = readings_collection.find_one(
                {"user_id": str(user_id)},
                {"_id": 0},
                sort=[("timestamp", -1)],
            )

            if reading is not None:
                return reading, "mongodb"
        except PyMongoError as exc:
            print("MongoDB read failed in get_latest_reading; reconnecting:", exc)
            _reset_mongo_globals(str(exc))

    if str(user_id) == "demo":
        reading = get_latest_csv_reading()

        if reading is not None:
            return reading.to_dict(), "csv_demo"

    if user_id:
        return build_simulated_meter_reading(user_id), "simulated_appliances"

    raise LookupError(
        "No energy readings exist for this account yet. "
        "Add an energy reading to populate this dashboard."
    )

   
def number_from_row(row, key):
    value = row[key]
    return round(float(value), 5)


def get_forecast_prediction():
    df = read_csv(
        "forecasting_data.csv",
        parse_timestamp=True,
    ).sort_values("timestamp")

    if df.empty:
        raise ValueError("The forecasting dataset is empty.")

    features = [
        "day_of_week",
        "month",
        "day_of_year",
        "energy_lag_1",
        "energy_lag_2",
        "energy_lag_7",
        "rolling_mean_7",
    ]

    missing = [col for col in features if col not in df.columns]
    if missing:
        raise ValueError(
            "Missing forecasting columns: " + ", ".join(missing)
        )

    model = load_cached_model("random_forest_forecasting.pkl")
    row = df.iloc[-1][features]

    prediction = model.predict(pd.DataFrame([row]))[0]
    return max(0.0, float(prediction))


def get_anomaly_result():
    df = read_csv(
        "powersense_cleaned.csv",
        parse_timestamp=True,
    ).sort_values("timestamp")

    if df.empty:
        raise ValueError("The electricity dataset is empty.")

    features = [
        "Global_active_power",
        "Global_reactive_power",
        "Voltage",
        "Global_intensity",
        "Sub_metering_1",
        "Sub_metering_2",
        "Sub_metering_3",
    ]

    missing = [col for col in features if col not in df.columns]
    if missing:
        raise ValueError(
            "Missing anomaly columns: " + ", ".join(missing)
        )

    X = pd.DataFrame([df.iloc[-1][features]])

    scaler = load_cached_model("anomaly_scaler.pkl")
    model = load_cached_model("isolation_forest.pkl")

    detected = int(model.predict(scaler.transform(X))[0]) == -1

    message = (
        "Unusual consumption pattern detected"
        if detected
        else "Normal consumption pattern"
    )
    return detected, message


def get_settings():
    user_id = authenticated_user_id() or "demo"
    ensure_mongodb_connected()
    if settings_collection is not None:
        try:
            saved = settings_collection.find_one(
                {"type": "alert_settings", "user_id": user_id},
                {"_id": 0},
            )
            if saved:
                saved.pop("type", None)
                saved.pop("user_id", None)
                merged = {**DEFAULT_SETTINGS, **saved}
                local_settings_by_user[user_id] = merged.copy()
                return merged
        except PyMongoError as exc:
            print("Unable to read MongoDB settings:", exc)
            _reset_mongo_globals(str(exc))
    return {**DEFAULT_SETTINGS, **local_settings_by_user.get(user_id, {})}


def save_settings(updates):
    user_id = authenticated_user_id() or "demo"
    current = {**DEFAULT_SETTINGS, **local_settings_by_user.get(user_id, {}), **updates}
    local_settings_by_user[user_id] = current.copy()

    ensure_mongodb_connected()
    if settings_collection is not None:
        try:
            settings_collection.update_one(
                {"type": "alert_settings", "user_id": user_id},
                {"$set": {**updates, "type": "alert_settings", "user_id": user_id}},
                upsert=True,
            )
            saved = settings_collection.find_one(
                {"type": "alert_settings", "user_id": user_id},
                {"_id": 0},
            )
            if saved:
                saved.pop("type", None)
                saved.pop("user_id", None)
                merged = {**DEFAULT_SETTINGS, **saved}
                local_settings_by_user[user_id] = merged.copy()
                return merged
        except PyMongoError as exc:
            print("Unable to save MongoDB settings; kept in local fallback:", exc)
            _reset_mongo_globals(str(exc))
    return current


def serialize_timestamp(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value) if value is not None else None



# ============================================================
# Simulated household appliance readings
# ============================================================

APPLIANCE_PROFILES = [
    {"appliance_id": "light", "appliance_name": "LED Light", "rated_power_watts": 12, "min_watts": 8, "max_watts": 12, "default_on": True},
    {"appliance_id": "fan", "appliance_name": "Fan", "rated_power_watts": 75, "min_watts": 35, "max_watts": 75, "default_on": True},
    {"appliance_id": "tv", "appliance_name": "Television", "rated_power_watts": 110, "min_watts": 45, "max_watts": 110, "default_on": False},
    {"appliance_id": "fridge", "appliance_name": "Refrigerator", "rated_power_watts": 150, "min_watts": 70, "max_watts": 150, "default_on": True},
    {"appliance_id": "ac", "appliance_name": "Air Conditioner", "rated_power_watts": 1200, "min_watts": 400, "max_watts": 1200, "default_on": False},
]
SIMULATION_INTERVAL_SECONDS = max(5, int(os.getenv("APPLIANCE_SIMULATION_INTERVAL_SECONDS", "5")))
_simulation_thread = None
_simulation_stop_event = threading.Event()
def _simulation_user_ids():
    """Return account IDs that should receive simulated appliance readings."""
    if users_collection is None:
        return ["demo"]

    try:
        user_ids = ["demo"]

        for user in users_collection.find({}, {"_id": 1}):
            user_ids.append(str(user["_id"]))

        return user_ids

    except Exception:
        app.logger.exception("Unable to fetch simulation user IDs")
        return ["demo"]


def get_appliance_state_map(user_id):
    """Return persisted switch states; first-time accounts receive demo defaults."""
    uid = str(user_id or "demo")
    defaults = {p["appliance_id"]: p["default_on"] for p in APPLIANCE_PROFILES}
    if uid in local_appliance_states_by_user:
        defaults.update(local_appliance_states_by_user[uid])

    ensure_mongodb_connected()
    if appliance_states_collection is None or not user_id:
        return defaults
    try:
        for record in appliance_states_collection.find({"user_id": uid}, {"_id": 0}):
            if record.get("appliance_id") in defaults:
                defaults[record["appliance_id"]] = bool(record.get("is_on", False))
        local_appliance_states_by_user[uid] = defaults.copy()
    except PyMongoError as exc:
        app.logger.warning("Could not read appliance switch states: %s", exc)
        _reset_mongo_globals(str(exc))
    return defaults


def generate_simulated_appliance_readings(user_id):
    """Save clearly labelled simulated readings that respect the persisted switches."""
    if appliance_readings_collection is None:
        return 0
    states = get_appliance_state_map(user_id)
    now = datetime.now(timezone.utc)
    documents = []
    for profile in APPLIANCE_PROFILES:
        is_on = states.get(profile["appliance_id"], profile["default_on"])
        power = round(random.uniform(profile["min_watts"], profile["max_watts"]), 2) if is_on else 0.0
        energy_kwh = round((power / 1000.0) * (SIMULATION_INTERVAL_SECONDS / 3600.0), 8)
        documents.append({
            "user_id": str(user_id),
            "appliance_id": profile["appliance_id"],
            "appliance_name": profile["appliance_name"],
            "is_on": bool(is_on),
            "rated_power_watts": profile["rated_power_watts"],
            "power_watts": power,
            "energy_kwh": energy_kwh,
            "timestamp": now,
            "source": "simulated",
        })
    appliance_readings_collection.insert_many(documents)
    return len(documents)


def _appliance_simulation_worker():
    """Background loop; only started by the main process when app.py is run directly."""
    while not _simulation_stop_event.is_set():
        try:
            if appliance_readings_collection is not None:
                for user_id in _simulation_user_ids():
                    generate_simulated_appliance_readings(user_id)
        except Exception:
            app.logger.exception("Appliance simulation cycle failed")
        _simulation_stop_event.wait(SIMULATION_INTERVAL_SECONDS)


def start_appliance_simulation():
    """Start one daemon thread if MongoDB is connected."""
    global _simulation_thread
    if appliance_readings_collection is None:
        app.logger.warning("Appliance simulation not started: MongoDB is unavailable.")
        return False
    if _simulation_thread is not None and _simulation_thread.is_alive():
        return True
    _simulation_stop_event.clear()
    _simulation_thread = threading.Thread(
        target=_appliance_simulation_worker,
        name="powersense-appliance-simulator",
        daemon=True,
    )
    _simulation_thread.start()
    app.logger.info(
        "Household appliance simulation started (interval=%s seconds).",
        SIMULATION_INTERVAL_SECONDS,
    )
    return True


def get_appliance_summary(user_id):
    """Return latest stored readings plus persisted on/off state for this account."""
    if not user_id:
        return []
    states = get_appliance_state_map(user_id)
    latest_by_appliance = []
    for profile in APPLIANCE_PROFILES:
        record = None
        if appliance_readings_collection is not None:
            try:
                record = appliance_readings_collection.find_one(
                    {"user_id": str(user_id), "appliance_id": profile["appliance_id"]},
                    {"_id": 0, "user_id": 0},
                    sort=[("timestamp", -1)],
                )
            except PyMongoError as exc:
                app.logger.warning("Could not read appliance reading: %s", exc)
                _reset_mongo_globals(str(exc))

        is_on = bool(states.get(profile["appliance_id"], profile["default_on"]))
        if record is None:
            record = {
                "appliance_id": profile["appliance_id"],
                "appliance_name": profile["appliance_name"],
                "rated_power_watts": profile["rated_power_watts"],
                "power_watts": 0.0,
                "energy_kwh": 0.0,
                "source": "simulated",
            }
        # Keep power_watts immediately consistent with switch state
        if not is_on:
            record["power_watts"] = 0.0
        elif float(record.get("power_watts", 0.0)) <= 0.0:
            record["power_watts"] = round(random.uniform(profile["min_watts"], profile["max_watts"]), 2)

        record["is_on"] = is_on
        record["timestamp"] = serialize_timestamp(record.get("timestamp"))
        latest_by_appliance.append(record)
    return latest_by_appliance


# ============================================================
# Login & Email OTP Registration
# ============================================================

_pending_otps = {}
OTP_EXPIRY_MINUTES = 10
OTP_RESEND_COOLDOWN_SECONDS = 30
OTP_MAX_ATTEMPTS = 5


def validate_registration_email(email):
    email_regex = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
    if not email_regex.match(email):
        return "Enter a valid email address (e.g. name@example.com)."
    local_part, domain_part = email.split("@", 1)
    if local_part.isdigit():
        return "Email username cannot contain only numbers."
    typo_domains = {
        "gamil.com": "gmail.com",
        "gmial.com": "gmail.com",
        "gmal.com": "gmail.com",
        "gmail.co": "gmail.com",
        "yaho.com": "yahoo.com",
        "yahooo.com": "yahoo.com",
        "hotmal.com": "hotmail.com",
        "outlok.com": "outlook.com",
    }
    if domain_part in typo_domains:
        return f"Invalid email domain '{domain_part}'. Did you mean '@{typo_domains[domain_part]}'?"
    return None




def validate_password_strength(password):
    if not isinstance(password, str) or len(password) < 4:
        return "Password must be at least 4 characters long."
    if not re.search(r"[A-Za-z]", password):
        return "Password must include at least one letter."
    if not re.search(r"\d", password):
        return "Password must include at least one number."
    if not re.search(r"[^A-Za-z0-9]", password):
        return "Password must include at least one special character."
    return None


def send_otp_email(to_email, otp_code, recipient_name="User"):
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASS", "").strip()
    smtp_from = os.getenv("SMTP_FROM", smtp_user).strip()

    if not smtp_user or not smtp_pass:
        return False, "SMTP_USER or SMTP_PASS is not configured in .env"

    msg = EmailMessage()
    msg["Subject"] = "PowerSense AI — Your Verification OTP"
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg.set_content(
        f"Hello {recipient_name},\n\n"
        f"Your PowerSense AI verification code is: {otp_code}\n\n"
        f"This code expires in {OTP_EXPIRY_MINUTES} minutes. Do not share it with anyone.\n\n"
        "— PowerSense AI"
    )

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)
    return True, None


@app.route("/api/register/send-otp", methods=["POST"])
def send_register_otp():
    ensure_mongodb_connected()
    if users_collection is None:
        return json_error("User database is unavailable.", status_code=503)

    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    if not name or not email or not isinstance(password, str):
        return json_error("Name, email, and password are required.", status_code=400)

    email_err = validate_registration_email(email)
    if email_err:
        return json_error(email_err, status_code=400)

    pw_err = validate_password_strength(password)
    if pw_err:
        return json_error(pw_err, status_code=400)

    try:
        if users_collection.find_one({"email": email}, {"_id": 1}):
            return json_error("An account with this email already exists.", status_code=409)
    except PyMongoError as exc:
        _reset_mongo_globals(str(exc))
        return json_error("Database unavailable. Please try again.", status_code=503)

    now = datetime.now(timezone.utc)
    existing = _pending_otps.get(email)
    if existing and (now - existing["sent_at"]).total_seconds() < OTP_RESEND_COOLDOWN_SECONDS:
        wait_sec = int(OTP_RESEND_COOLDOWN_SECONDS - (now - existing["sent_at"]).total_seconds()) + 1
        return json_error(f"Please wait {wait_sec}s before requesting a new OTP.", status_code=429)

    otp_code = f"{secrets.randbelow(9000) + 1000}"
    _pending_otps[email] = {
        "otp_hash": generate_password_hash(otp_code),
        "expires_at": now + timedelta(minutes=OTP_EXPIRY_MINUTES),
        "sent_at": now,
        "attempts": 0,
    }

    try:
        sent, reason = send_otp_email(email, otp_code, name)
    except Exception as exc:
        app.logger.exception("SMTP OTP send failed")
        return json_error(f"Failed to send OTP email: {exc}", status_code=502)

    if sent:
        return jsonify({
            "status": "success",
            "smtp_configured": True,
            "message": f"OTP sent to {email}. Check your inbox (and spam folder).",
        }), 200

    # Local dev fallback when SMTP credentials aren't in .env yet
    print(f"[PowerSense DEV OTP] {email} -> {otp_code} ({reason})")
    return jsonify({
        "status": "success",
        "smtp_configured": False,
        "dev_otp": otp_code,
        "message": f"SMTP not configured in .env yet. Use test OTP: {otp_code}",
    }), 200


@app.route("/api/register", methods=["POST"])
def register():
    if users_collection is None:
        return json_error(
            "User database is unavailable.",
            status_code=503,
        )

    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    otp = str(data.get("otp", "")).strip()

    if not name or not email or not isinstance(password, str):
        return json_error(
            "Name, email, and password are required.",
            status_code=400,
        )

    email_err = validate_registration_email(email)
    if email_err:
        return json_error(email_err, status_code=400)

    pw_err = validate_password_strength(password)
    if pw_err:
        return json_error(pw_err, status_code=400)

    if not otp or not otp.isdigit() or len(otp) != 4:
        return json_error("Enter the 4-digit OTP sent to your email.", status_code=400)

    pending = _pending_otps.get(email)
    if not pending:
        return json_error("No OTP found for this email. Please request an OTP first.", status_code=400)

    now = datetime.now(timezone.utc)
    if now > pending["expires_at"]:
        _pending_otps.pop(email, None)
        return json_error("OTP has expired. Please request a new OTP.", status_code=400)

    if pending["attempts"] >= OTP_MAX_ATTEMPTS:
        _pending_otps.pop(email, None)
        return json_error("Too many invalid OTP attempts. Please request a new OTP.", status_code=429)

    if not check_password_hash(pending["otp_hash"], otp):
        pending["attempts"] += 1
        return json_error("Invalid OTP code. Please check and try again.", status_code=400)

    _pending_otps.pop(email, None)

    try:
        user = {
            "name": name,
            "email": email,
            "password_hash": generate_password_hash(password),
            "email_verified": True,
            "created_at": datetime.now(timezone.utc),
            "role": "user",
        }

        result = users_collection.insert_one(user)

        session.clear()
        session.permanent = True
        session["user_id"] = str(result.inserted_id)

        return jsonify({
            "status": "success",
            "message": "Registration successful.",
            "user": {
                "name": name,
                "email": email,
            },
        }), 201

    except Exception as exc:
        from pymongo.errors import DuplicateKeyError

        if isinstance(exc, DuplicateKeyError):
            return json_error(
                "An account with this email already exists.",
                status_code=409,
            )

        app.logger.exception("Registration failed")
        return json_error("Registration failed. Please try again.", status_code=500)



_pending_login_otps = {}


@app.route("/api/login/send-otp", methods=["POST"])
def send_login_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    if not email or not isinstance(password, str) or not password:
        return json_error("Email and password are required.", status_code=400)

    # Demo account logs in directly without needing an external inbox
    if email == DEMO_EMAIL.lower() and password == DEMO_PASSWORD:
        session.clear()
        session.permanent = True
        session["user_id"] = "demo"
        session["demo_user"] = True
        return jsonify({
            "status": "success",
            "otp_required": False,
            "message": "Demo login successful.",
            "user": {
                "name": "PowerSense Demo User",
                "email": DEMO_EMAIL,
            },
        }), 200

    ensure_mongodb_connected()
    if users_collection is None:
        return json_error("User database is unavailable.", status_code=503)

    try:
        user = users_collection.find_one({"email": email})
        if not user or not check_password_hash(user.get("password_hash", ""), password):
            return json_error("Invalid email or password.", status_code=401)
    except PyMongoError as exc:
        _reset_mongo_globals(str(exc))
        return json_error("Database unavailable. Please try again.", status_code=503)

    now = datetime.now(timezone.utc)
    existing = _pending_login_otps.get(email)
    if existing and (now - existing["sent_at"]).total_seconds() < OTP_RESEND_COOLDOWN_SECONDS:
        wait_sec = int(OTP_RESEND_COOLDOWN_SECONDS - (now - existing["sent_at"]).total_seconds()) + 1
        return json_error(f"Please wait {wait_sec}s before requesting a new OTP.", status_code=429)

    otp_code = f"{secrets.randbelow(9000) + 1000}"
    _pending_login_otps[email] = {
        "otp_hash": generate_password_hash(otp_code),
        "expires_at": now + timedelta(minutes=OTP_EXPIRY_MINUTES),
        "sent_at": now,
        "attempts": 0,
    }

    try:
        sent, reason = send_otp_email(email, otp_code, user.get("name", "User"))
    except Exception as exc:
        app.logger.exception("SMTP login OTP send failed")
        return json_error(f"Failed to send login OTP email: {exc}", status_code=502)

    if sent:
        return jsonify({
            "status": "success",
            "otp_required": True,
            "smtp_configured": True,
            "message": f"Login OTP sent to {email}. Check your inbox.",
        }), 200

    print(f"[PowerSense DEV LOGIN OTP] {email} -> {otp_code} ({reason})")
    return jsonify({
        "status": "success",
        "otp_required": True,
        "smtp_configured": False,
        "dev_otp": otp_code,
        "message": f"SMTP not configured in .env yet. Use test login OTP: {otp_code}",
    }), 200


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    otp = str(data.get("otp", "")).strip()

    if not isinstance(password, str):
        return json_error("Invalid email or password.", status_code=401)

    # Demo account
    if (
        email == DEMO_EMAIL.lower()
        and password == DEMO_PASSWORD
    ):
        session.clear()
        session.permanent = True
        session["user_id"] = "demo"
        session["demo_user"] = True

        return jsonify({
            "status": "success",
            "message": "Demo login successful.",
            "user": {
                "name": "PowerSense Demo User",
                "email": DEMO_EMAIL,
            },
        }), 200

    ensure_mongodb_connected()
    if users_collection is None:
        return json_error(
            "User database is unavailable.",
            status_code=503,
        )

    try:
        user = users_collection.find_one({"email": email})

        if not user or not check_password_hash(
            user.get("password_hash", ""),
            password,
        ):
            return json_error("Invalid email or password.", status_code=401)

        if not otp or not otp.isdigit() or len(otp) != 4:
            return json_error("Enter the 4-digit OTP sent to your email.", status_code=400)

        pending = _pending_login_otps.get(email)
        if not pending:
            return json_error("No login OTP found. Please request an OTP first.", status_code=400)

        now = datetime.now(timezone.utc)
        if now > pending["expires_at"]:
            _pending_login_otps.pop(email, None)
            return json_error("Login OTP has expired. Please request a new OTP.", status_code=400)

        if pending["attempts"] >= OTP_MAX_ATTEMPTS:
            _pending_login_otps.pop(email, None)
            return json_error("Too many invalid OTP attempts. Please request a new OTP.", status_code=429)

        if not check_password_hash(pending["otp_hash"], otp):
            pending["attempts"] += 1
            return json_error("Invalid OTP code. Please check and try again.", status_code=400)

        _pending_login_otps.pop(email, None)

        session.clear()
        session.permanent = True
        session["user_id"] = str(user["_id"])

        return jsonify({
            "status": "success",
            "message": "Login successful.",
            "user": {
                "name": user.get("name", "PowerSense user"),
                "email": user["email"],
            },
        }), 200

    except Exception as exc:
        app.logger.exception("Login failed")
        return json_error("Unable to log in. Please try again.", status_code=500)

# ============================================================
# Mobile Login API
# ============================================================

@app.route("/api/mobile/login", methods=["POST"])
def mobile_login():
    data = request.get_json(silent=True) or {}

    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")

    if not email or not isinstance(password, str) or not password:
        return json_error("Email and password are required.", status_code=400)

    # Demo account
    if email == DEMO_EMAIL.lower() and password == DEMO_PASSWORD:
        token = create_mobile_token("demo")

        return jsonify({
            "status": "success",
            "message": "Mobile demo login successful.",
            "access_token": token,
            "token_type": "Bearer",
            "user": {
                "name": "PowerSense user",
                "email": DEMO_EMAIL,
            },
        }), 200

    if users_collection is None:
        return json_error("User database is unavailable.", status_code=503)

    try:
        user = users_collection.find_one({"email": email})

        if not user or not check_password_hash(
            user.get("password_hash", ""),
            password,
        ):
            return json_error("Invalid email or password.", status_code=401)

        token = create_mobile_token(str(user["_id"]))

        return jsonify({
            "status": "success",
            "message": "Mobile login successful.",
            "access_token": token,
            "token_type": "Bearer",
            "user": {
                "name": user.get("name", "PowerSense user"),
                "email": user.get("email", ""),
            },
        }), 200

    except Exception:
        app.logger.exception("Mobile login failed")
        return json_error("Unable to log in. Please try again.", status_code=500)
# ============================================================
# User authentication
# ============================================================

@app.route("/api/me", methods=["GET"])
def current_user():
    # Supports both web session and mobile JWT
    user_id = authenticated_user_id()

    if not user_id:
        return json_error("Not logged in.", status_code=401)

    # Demo account
    if user_id == "demo":
        return jsonify({
            "status": "success",
            "user": {
                "name": "PowerSense Demo User",
                "email": DEMO_EMAIL,
                "role": "demo",
                "created_at": None,
                "phone": "",
                "location": "Demo Household",
                "meter_id": "DEMO-MTR-001",
            },
        }), 200

    # Registered account
    if users_collection is None:
        return json_error(
            "User database is unavailable.",
            status_code=503,
        )

    try:
        from bson import ObjectId

        if not ObjectId.is_valid(user_id):
            return json_error(
                "Please log in again.",
                status_code=401,
            )

        user = users_collection.find_one(
            {"_id": ObjectId(user_id)},
            {"password_hash": 0},
        )

        if not user:
            if session.get("user_id") == user_id:
                session.clear()

            return json_error(
                "Please log in again.",
                status_code=401,
            )

        return jsonify({
            "status": "success",
            "user": {
                "name": user.get("name", "PowerSense user"),
                "email": user.get("email", ""),
                "role": user.get("role", "user"),
                "created_at": serialize_timestamp(user.get("created_at")),
                "phone": user.get("phone", ""),
                "location": user.get("location", ""),
                "meter_id": user.get("meter_id", ""),
            },
        }), 200

    except Exception:
        app.logger.exception("User verification failed")
        return json_error(
            "Unable to verify your login.",
            status_code=401,
        )


 
    


   

   





@app.route("/api/profile", methods=["GET", "PUT"])
@login_required
def user_profile():
    user_id = authenticated_user_id()

    if user_id == "demo":
        if request.method == "PUT":
            return json_error("Demo account profile cannot be modified.", status_code=403)
        return jsonify({
            "status": "success",
            "profile": {
                "name": "PowerSense Demo User",
                "email": DEMO_EMAIL,
                "role": "demo",
                "created_at": None,
                "phone": "",
                "location": "Demo Household",
                "meter_id": "DEMO-MTR-001",
                "reading_count": 0,
            },
        }), 200

    ensure_mongodb_connected()
    if users_collection is None:
        return json_error("User database is unavailable.", status_code=503)

    try:
        from bson import ObjectId
        if not ObjectId.is_valid(user_id):
            return json_error("Invalid user session.", status_code=401)

        if request.method == "GET":
            user = users_collection.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
            if not user:
                return json_error("User not found.", status_code=404)

            reading_count = 0
            if readings_collection is not None:
                try:
                    reading_count = readings_collection.count_documents({"user_id": user_id})
                except PyMongoError:
                    reading_count = 0

            return jsonify({
                "status": "success",
                "profile": {
                    "name": user.get("name", "PowerSense user"),
                    "email": user.get("email", ""),
                    "role": user.get("role", "user"),
                    "created_at": serialize_timestamp(user.get("created_at")),
                    "phone": user.get("phone", ""),
                    "location": user.get("location", ""),
                    "meter_id": user.get("meter_id", ""),
                    "reading_count": reading_count,
                },
            }), 200

        # PUT: update profile fields
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        phone = str(data.get("phone", "")).strip()[:30]
        location = str(data.get("location", "")).strip()[:120]
        meter_id = str(data.get("meter_id", "")).strip()[:60]

        if not name or len(name) < 2 or len(name) > 80:
            return json_error("Name must be between 2 and 80 characters.", status_code=400)

        users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "name": name,
                    "phone": phone,
                    "location": location,
                    "meter_id": meter_id,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
        updated = users_collection.find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
        return jsonify({
            "status": "success",
            "message": "Profile updated successfully.",
            "profile": {
                "name": updated.get("name", name),
                "email": updated.get("email", ""),
                "role": updated.get("role", "user"),
                "created_at": serialize_timestamp(updated.get("created_at")),
                "phone": updated.get("phone", ""),
                "location": updated.get("location", ""),
                "meter_id": updated.get("meter_id", ""),
            },
        }), 200

    except PyMongoError as exc:
        _reset_mongo_globals(str(exc))
        return json_error("Database connection lost while updating profile.", exc, 503)
    except Exception as exc:
        return json_error("Unable to process profile request.", exc)


@app.route("/api/profile/password", methods=["PUT"])
@login_required
def change_profile_password():
    user_id = authenticated_user_id()
    if user_id == "demo":
        return json_error("Demo account password cannot be changed.", status_code=403)

    ensure_mongodb_connected()
    if users_collection is None:
        return json_error("User database is unavailable.", status_code=503)

    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    if not isinstance(current_password, str) or not isinstance(new_password, str):
        return json_error("Invalid password payload.", status_code=400)

    pw_err = validate_password_strength(new_password)
    if pw_err:
        return json_error(pw_err, status_code=400)

    try:
        from bson import ObjectId
        if not ObjectId.is_valid(user_id):
            return json_error("Invalid user session.", status_code=401)

        user = users_collection.find_one({"_id": ObjectId(user_id)})
        if not user or not check_password_hash(user.get("password_hash", ""), current_password):
            return json_error("Current password is incorrect.", status_code=401)

        users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"password_hash": generate_password_hash(new_password), "updated_at": datetime.now(timezone.utc)}},
        )
        return jsonify({"status": "success", "message": "Password updated successfully."}), 200
    except PyMongoError as exc:
        _reset_mongo_globals(str(exc))
        return json_error("Database connection lost while updating password.", exc, 503)
    except Exception as exc:
        return json_error("Unable to update password.", exc)


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({
        "status": "success",
        "message": "Logged out successfully.",
    })

 
        

# ============================================================
# Health and MongoDB status
# ============================================================

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "success",
        "message": "PowerSense AI backend is running",
        "mongodb": "connected" if mongo_client is not None else "disconnected",
    })


@app.route("/api/mongodb-status", methods=["GET"])
def mongodb_status():
    ensure_mongodb_connected()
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
            "database": os.getenv("MONGO_DB_NAME"),
            "collection": "readings",
            "reading_count": count,
        })
    except Exception as exc:
        return json_error("MongoDB is disconnected", exc, 503)


# ============================================================
# Dashboard
# ============================================================

@app.route("/api/dashboard", methods=["GET"])
@login_required
def dashboard():
    try:
        user_id = authenticated_user_id()

        try:
            latest, source = get_latest_reading(user_id)
        except LookupError:
            return jsonify({
                "status": "success",
                "latest_reading": None,
                "forecast": {
                    "predicted_energy_kwh": None
                },
                "anomaly": {
                    "detected": None,
                    "message": "Add your first energy reading to start personal analysis."
                },
                "reading_source": "no_personal_data",
                "model_source": "waiting_for_personal_data",
                "appliances": get_appliance_summary(user_id),
                "appliance_data_source": "simulated"
            })

        if isinstance(latest, dict):
            timestamp = latest.get("timestamp")
        else:
            timestamp = latest["timestamp"]

        timestamp = serialize_timestamp(timestamp)

        if user_id == "demo":
            predicted_energy = get_forecast_prediction()
            anomaly_detected, anomaly_message = get_anomaly_result()
            model_source = "historical_dataset_and_trained_models"
        else:
            # Estimate daily forecast from current load & run isolation forest on live reading
            active_kw = float(latest.get("Global_active_power", 0.0) if isinstance(latest, dict) else latest["Global_active_power"])
            predicted_energy = round(max(0.0, active_kw * 8.0), 2)
            try:
                scaler = load_cached_model("anomaly_scaler.pkl")
                model = load_cached_model("isolation_forest.pkl")
                row_dict = latest if isinstance(latest, dict) else latest.to_dict()
                feat_cols = [
                    "Global_active_power",
                    "Global_reactive_power",
                    "Voltage",
                    "Global_intensity",
                    "Sub_metering_1",
                    "Sub_metering_2",
                    "Sub_metering_3",
                ]
                X = pd.DataFrame([{col: float(row_dict.get(col, 0.0)) for col in feat_cols}])
                anomaly_detected = int(model.predict(scaler.transform(X))[0]) == -1
                anomaly_message = (
                    "Unusual consumption pattern detected"
                    if anomaly_detected
                    else "Normal consumption pattern"
                )
            except Exception:
                anomaly_detected = False
                anomaly_message = "Normal consumption pattern"
            model_source = "live_simulated_and_trained_model"

        return jsonify({
            "status": "success",
            "latest_reading": {
                "timestamp": timestamp,
                "voltage": number_from_row(latest, "Voltage"),
                "current": number_from_row(latest, "Global_intensity"),
                "active_power": number_from_row(
                    latest, "Global_active_power"
                ),
                "energy_kwh": number_from_row(latest, "energy_kwh"),
            },
            "forecast": {
                "predicted_energy_kwh": (
                    round(predicted_energy, 2)
                    if predicted_energy is not None
                    else None
                ),
            },
            "anomaly": {
                "detected": anomaly_detected,
                "message": anomaly_message,
            },
            "reading_source": source,
            "model_source": model_source,
            "appliances": get_appliance_summary(user_id),
            "appliance_data_source": "simulated",
        })

    except Exception as exc:
        traceback.print_exc()
        return json_error("Unable to load dashboard data", exc)


# ============================================================
# Forecast and anomaly APIs
# ============================================================

@app.route("/api/forecast", methods=["GET"])
@login_required
def forecast():
    try:
        return jsonify({
            "status": "success",
            "predicted_energy_kwh": round(get_forecast_prediction(), 2),
            "source": "historical_dataset_and_trained_model",
        })
    except Exception as exc:
        return json_error("Unable to generate energy forecast", exc)


@app.route("/api/anomaly", methods=["GET"])
@login_required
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
        return json_error("Unable to perform anomaly detection", exc)


# ============================================================
# Electricity history
# ============================================================

@app.route("/api/history", methods=["GET"])
@login_required
def history():
    if readings_collection is not None:
        try:
            records = list(
                readings_collection.find({"user_id": authenticated_user_id()}, {"_id": 0, "user_id": 0})
                .sort("timestamp", -1)
                .limit(20)
            )

            if records:
                for record in records:
                    record["timestamp"] = serialize_timestamp(
                        record.get("timestamp")
                    )

                return jsonify({
                    "status": "success",
                    "source": "mongodb",
                    "data": records,
                })
        except Exception as exc:
            print("MongoDB history failed; trying CSV:", exc)

    # Fallback to grouped simulated appliance snapshots for this user
    if appliance_readings_collection is not None:
        try:
            pipeline = [
                {"$match": {"user_id": authenticated_user_id()}},
                {
                    "$group": {
                        "_id": "$timestamp",
                        "total_watts": {"$sum": "$power_watts"},
                        "energy_kwh": {"$sum": "$energy_kwh"},
                    }
                },
                {"$sort": {"_id": -1}},
                {"$limit": 20},
            ]
            grouped = list(appliance_readings_collection.aggregate(pipeline))
            if grouped:
                sim_records = []
                for g in grouped:
                    watts = float(g.get("total_watts", 0.0))
                    voltage = 230.0
                    sim_records.append({
                        "timestamp": serialize_timestamp(g.get("_id")),
                        "Voltage": voltage,
                        "Global_intensity": round(watts / voltage, 2),
                        "Global_active_power": round(watts / 1000.0, 4),
                        "energy_kwh": round(float(g.get("energy_kwh", 0.0)), 6),
                    })
                return jsonify({
                    "status": "success",
                    "source": "simulated_appliances",
                    "data": sim_records,
                })
        except PyMongoError:
            pass

    return jsonify({
        "status": "success",
        "source": "mongodb",
        "data": []
    })
@app.route("/api/dataset-history", methods=["GET"])
@login_required
def dataset_history():
    try:
        df = read_csv(
            "powersense_cleaned.csv",
            parse_timestamp=True,
        ).sort_values("timestamp", ascending=False)

        if df.empty:
            return jsonify({
                "status": "success",
                "source": "training_dataset",
                "data": []
            })

        # Display only the latest 20 dataset records
        records = df.head(20).copy()

        records["timestamp"] = records["timestamp"].apply(
            serialize_timestamp
        )

        records = records.astype(object).where(
            records.notna(), None
        )

        return jsonify({
            "status": "success",
            "source": "training_dataset",
            "data": records.to_dict(orient="records")
        })

    except Exception as exc:
        traceback.print_exc()
        return json_error("Unable to load training dataset history", exc)

# ============================================================
# Usage charts: week, month, year
# ============================================================

@app.route("/api/usage", methods=["GET"])
@login_required
def usage():
    period = request.args.get("period", "week").lower()

    if period not in ("week", "month", "year"):
        return json_error(
            "Period must be 'week', 'month', or 'year'.",
            status_code=400,
        )

    try:
        df = None
        source = "csv"

        if readings_collection is not None:
            try:
                records = list(
                    readings_collection.find(
                        {"user_id": authenticated_user_id()},
                        {"_id": 0, "timestamp": 1, "energy_kwh": 1},
                    )
                )
                if records:
                    df = pd.DataFrame(records)
                    source = "mongodb"
            except Exception as exc:
                print("MongoDB usage query failed:", exc)

        if df is None or df.empty:
            # Fallback to this account's simulated appliance history, clearly labelled.
            if appliance_readings_collection is not None:
                appliance_records = list(appliance_readings_collection.find(
                    {"user_id": authenticated_user_id()},
                    {"_id": 0, "timestamp": 1, "energy_kwh": 1},
                ))
                if appliance_records:
                    df = pd.DataFrame(appliance_records)
                    source = "simulated_appliances"
            if df is None or df.empty:
                return jsonify({"status": "success", "period": period, "source": "mongodb", "data": []})

        if not {"timestamp", "energy_kwh"}.issubset(df.columns):
            raise ValueError("Data must contain timestamp and energy_kwh.")

        df = df[["timestamp", "energy_kwh"]].copy()
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        df["energy_kwh"] = pd.to_numeric(
            df["energy_kwh"], errors="coerce"
        )
        df = df.dropna(subset=["timestamp", "energy_kwh"])

        if period == "week":
            df["period"] = df["timestamp"].dt.dayofweek
            labels = {
                0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu",
                4: "Fri", 5: "Sat", 6: "Sun",
            }
            grouped = df.groupby("period")["energy_kwh"].sum() if source == "simulated_appliances" else df.groupby("period")["energy_kwh"].mean()
            data = [
                {
                    "period": labels[key],
                    "energy_kwh": round(float(grouped[key]), 3),
                }
                for key in range(7)
                if key in grouped.index
            ]

        elif period == "month":
            df["period"] = df["timestamp"].dt.to_period("M").astype(str)
            grouped = (df.groupby("period")["energy_kwh"].sum() if source == "simulated_appliances" else df.groupby("period")["energy_kwh"].mean()).tail(12)
            data = [
                {"period": str(key), "energy_kwh": round(float(value), 3)}
                for key, value in grouped.items()
            ]

        else:
            df["period"] = df["timestamp"].dt.year
            grouped = df.groupby("period")["energy_kwh"].sum() if source == "simulated_appliances" else df.groupby("period")["energy_kwh"].mean()
            data = [
                {"period": str(key), "energy_kwh": round(float(value), 3)}
                for key, value in grouped.items()
            ]

        return jsonify({
            "status": "success",
            "period": period,
            "source": source,
            "data": data,
        })

    except Exception as exc:
        traceback.print_exc()
        return json_error("Unable to load usage data", exc)


# ============================================================
# Forecast history
# ============================================================

@app.route("/api/forecast-history", methods=["GET"])
@login_required
def forecast_history():
    try:
        user_id = authenticated_user_id()

        # For registered accounts, build forecast history from their own readings/appliances
        if user_id != "demo":
            personal_points = []
            if appliance_readings_collection is not None:
                try:
                    pipeline = [
                        {"$match": {"user_id": str(user_id)}},
                        {
                            "$group": {
                                "_id": "$timestamp",
                                "energy_kwh": {"$sum": "$energy_kwh"},
                                "total_watts": {"$sum": "$power_watts"},
                            }
                        },
                        {"$sort": {"_id": -1}},
                        {"$limit": 20},
                    ]
                    rows = list(appliance_readings_collection.aggregate(pipeline))
                    rows.reverse()
                    for r in rows:
                        ts = r.get("_id")
                        ts_label = ts.strftime("%H:%M:%S") if hasattr(ts, "strftime") else str(ts)
                        actual_kwh = round(float(r.get("energy_kwh", 0.0)), 5)
                        watts = float(r.get("total_watts", 0.0))
                        # Predicted energy for interval based on rated/average load
                        pred_kwh = round(max(0.0, (watts / 1000.0) * (SIMULATION_INTERVAL_SECONDS / 3600.0) * 1.05), 5)
                        personal_points.append({
                            "timestamp": ts_label,
                            "actual_energy_kwh": actual_kwh,
                            "predicted_energy_kwh": pred_kwh,
                        })
                except PyMongoError:
                    pass

            if not personal_points:
                latest, _ = get_latest_reading(user_id)
                base_kwh = round(float(latest.get("energy_kwh", 0.0) if isinstance(latest, dict) else latest["energy_kwh"]), 4)
                active_kw = float(latest.get("Global_active_power", 0.0) if isinstance(latest, dict) else latest["Global_active_power"])
                for idx in range(7):
                    day_label = (datetime.now(timezone.utc) + timedelta(days=idx)).strftime("%Y-%m-%d")
                    personal_points.append({
                        "timestamp": day_label,
                        "actual_energy_kwh": round(base_kwh if idx == 0 else active_kw * (7.5 + (idx % 3) * 0.4), 3),
                        "predicted_energy_kwh": round(active_kw * 8.0, 3),
                    })

            return jsonify({
                "status": "success",
                "source": "live_simulated_and_trained_model",
                "data": personal_points,
            })

        df = read_csv(
            "forecasting_data.csv",
            parse_timestamp=True,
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
            raise ValueError("Missing columns: " + ", ".join(missing))

        test_data = df.iloc[int(len(df) * 0.8):].copy()
        if test_data.empty:
            raise ValueError("Not enough data for forecast history.")

        model = load_cached_model("random_forest_forecasting.pkl")
        test_data["predicted_energy_kwh"] = model.predict(
            test_data[features]
        )
        test_data = test_data.tail(30)

        data = []
        for _, row in test_data.iterrows():
            data.append({
                "timestamp": row["timestamp"].strftime("%Y-%m-%d"),
                "actual_energy_kwh": round(float(row["energy_kwh"]), 3),
                "predicted_energy_kwh": round(
                    float(row["predicted_energy_kwh"]), 3
                ),
            })

        return jsonify({
            "status": "success",
            "source": "trained_model",
            "data": data,
        })

    except Exception as exc:
        return json_error("Unable to load forecast history", exc)


# ============================================================
# Anomaly history
# ============================================================

@app.route("/api/anomaly-history", methods=["GET"])
@login_required
def anomaly_history():
    try:
        path = DATASET_DIR / "daily_anomaly_summary.csv"

        if not path.exists():
            return jsonify({
                "status": "success",
                "source": "csv",
                "data": [],
                "message": "Daily anomaly summary file was not found.",
            })

        df = pd.read_csv(path)
        return jsonify({
            "status": "success",
            "source": "csv",
            "data": df.tail(30).to_dict(orient="records"),
        })
    except Exception as exc:
        return json_error("Unable to load anomaly history", exc)


# ============================================================
# Add a reading to MongoDB
# ============================================================

@app.route("/api/readings", methods=["POST"])
@login_required
def add_reading():
    if readings_collection is None:
        return json_error(
            "MongoDB is unavailable. Cannot save a new reading.",
            status_code=503,
        )

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return json_error("Send the reading as a JSON object.", status_code=400)

    required = [
        "Voltage",
        "Global_intensity",
        "Global_active_power",
        "energy_kwh",
    ]
    missing = [field for field in required if field not in data]

    if missing:
        return json_error(
            "Missing required fields: " + ", ".join(missing),
            status_code=400,
        )

    try:
        reading = data.copy()
        reading["user_id"] = authenticated_user_id()
        reading.setdefault("timestamp", datetime.now(timezone.utc))
        readings_collection.insert_one(reading)

        return jsonify({
            "status": "success",
            "message": "Reading saved successfully",
        }), 201
    except Exception as exc:
        return json_error("Unable to save reading", exc)



# ============================================================
# Household appliance dashboard and history APIs
# ============================================================

@app.route("/api/appliances/state", methods=["GET", "POST"])
@login_required
def appliance_state():
    user_id = authenticated_user_id()
    if request.method == "GET":
        states = get_appliance_state_map(user_id)
        return jsonify({"status": "success", "source": "simulated", "states": states})

    data = request.get_json(silent=True) or {}
    appliance_id = str(data.get("appliance_id", ""))
    if appliance_id not in {p["appliance_id"] for p in APPLIANCE_PROFILES}:
        return json_error("Unknown appliance_id.", status_code=400)
    if not isinstance(data.get("is_on"), bool):
        return json_error("is_on must be true or false.", status_code=400)

    uid = str(user_id)
    current_states = get_appliance_state_map(uid)
    current_states[appliance_id] = data["is_on"]
    local_appliance_states_by_user[uid] = current_states

    ensure_mongodb_connected()
    if appliance_states_collection is not None:
        try:
            appliance_states_collection.update_one(
                {"user_id": uid, "appliance_id": appliance_id},
                {"$set": {"user_id": uid, "appliance_id": appliance_id,
                          "is_on": data["is_on"], "updated_at": datetime.now(timezone.utc)}},
                upsert=True,
            )
            return jsonify({"status": "success", "appliance_id": appliance_id,
                            "is_on": data["is_on"], "source": "mongodb"})
        except PyMongoError as exc:
            app.logger.warning("MongoDB appliance state save failed; kept in local fallback: %s", exc)
            _reset_mongo_globals(str(exc))

    return jsonify({"status": "success", "appliance_id": appliance_id,
                    "is_on": data["is_on"], "source": "local_fallback"})


@app.route("/api/appliances/dashboard", methods=["GET"])
@login_required
def appliance_dashboard():
    user_id = authenticated_user_id()
    try:
        latest = get_appliance_summary(user_id)
        total_power = round(sum(float(item.get("power_watts", 0)) for item in latest), 2)
        return jsonify({
            "status": "success",
            "source": "simulated",
            "count": len(latest),
            "total_power_watts": total_power,
            "appliances": latest,
            "message": (
                "These are simulated demo readings, not measurements from physical sensors."
            ),
        })
    except Exception as exc:
        return json_error("Unable to load appliance dashboard", exc)


@app.route("/api/appliances/history", methods=["GET"])
@login_required
def appliance_history():
    if appliance_readings_collection is None:
        return jsonify({
            "status": "success",
            "source": "simulated",
            "count": 0,
            "data": [],
            "message": "MongoDB is unavailable; simulated appliance history cannot be stored.",
        })

    try:
        try:
            limit = int(request.args.get("limit", "100"))
        except ValueError:
            return json_error("limit must be an integer.", status_code=400)
        limit = max(1, min(limit, 500))

        records = list(
            appliance_readings_collection.find(
                {"user_id": authenticated_user_id()},
                {"_id": 0, "user_id": 0},
            ).sort("timestamp", -1).limit(limit)
        )
        for record in records:
            record["timestamp"] = serialize_timestamp(record.get("timestamp"))

        return jsonify({
            "status": "success",
            "source": "simulated",
            "count": len(records),
            "data": records,
            "message": "All records are simulated demo readings.",
        })
    except Exception as exc:
        return json_error("Unable to load appliance history", exc)


# ============================================================
# Alert settings
# ============================================================

@app.route("/api/alert-settings", methods=["GET"])
@login_required
def get_alert_settings():
    try:
        return jsonify({
            "status": "success",
            "settings": get_settings(),
        })
    except Exception as exc:
        return json_error("Unable to load alert settings", exc)


@app.route("/api/alert-settings", methods=["PUT"])
@login_required
def update_alert_settings():
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return json_error(
            "Provide alert settings as a JSON object.",
            status_code=400,
        )

    updates = {
        key: value
        for key, value in data.items()
        if key in DEFAULT_SETTINGS
    }

    if not updates:
        return json_error(
            "No recognized settings were provided.",
            status_code=400,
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
        if field in updates and not isinstance(updates[field], bool):
            return json_error(
                f"{field} must be true or false.",
                status_code=400,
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
                    f"{field} must be a positive number.",
                    status_code=400,
                )

    try:
        saved = save_settings(updates)
        return jsonify({
            "status": "success",
            "message": "Alert settings updated",
            "settings": saved,
        })
    except Exception as exc:
        return json_error("Unable to save alert settings", exc)


# ============================================================
# Alerts
# ============================================================

@app.route("/api/alerts", methods=["GET"])
@login_required
def alerts():
    try:
        settings = get_settings()
        results = []
        reading_timestamp = None
        reading_source = "historical_dataset"

        try:
            latest, reading_source = get_latest_reading(authenticated_user_id())
            reading_timestamp = serialize_timestamp(
                latest.get("timestamp")
                if isinstance(latest, dict)
                else latest["timestamp"]
            )

            current = float(latest["Global_intensity"])
            energy = float(latest["energy_kwh"])

            if (
                settings["over_current_alerts"]
                and current > settings["current_threshold"]
            ):
                results.append({
                    "type": "over_current",
                    "severity": "high",
                    "message": (
                        f"Current is {current:.2f} A, above the "
                        f"configured threshold of "
                        f"{settings['current_threshold']} A"
                    ),
                })

            if (
                settings["high_energy_alerts"]
                and energy > settings["high_energy_threshold"]
            ):
                results.append({
                    "type": "high_energy",
                    "severity": "medium",
                    "message": (
                        f"Energy usage is {energy:.2f} kWh, above the "
                        f"configured threshold of "
                        f"{settings['high_energy_threshold']} kWh"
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
                        "severity": "high",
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
                        "severity": "medium",
                        "message": (
                            f"Predicted energy usage is {prediction:.2f} kWh, "
                            f"above the configured threshold of "
                            f"{settings['forecast_threshold']} kWh"
                        ),
                    })
        except Exception as exc:
            print("Forecast alert check failed:", exc)

        user_id = authenticated_user_id()
        if alerts_collection is not None:
            for alert in results:
                try:
                    record = {
                        **alert,
                        "user_id": user_id,
                        "reading_timestamp": reading_timestamp,
                        "reading_source": reading_source,
                        "created_at": datetime.now(timezone.utc),
                    }
                    alerts_collection.update_one(
                        {
                            "user_id": user_id,
                            "type": alert["type"],
                            "reading_timestamp": reading_timestamp,
                        },
                        {"$setOnInsert": record},
                        upsert=True,
                    )
                except Exception as exc:
                    print("Unable to save alert:", exc)

        return jsonify({
            "status": "success",
            "count": len(results),
            "alerts": results,
            "source": reading_source,
        })

    except Exception as exc:
        traceback.print_exc()
        return json_error("Unable to load alerts", exc)


@app.route("/api/alert-history", methods=["GET"])
@login_required
def alert_history():
    if alerts_collection is None:
        return jsonify({
            "status": "success",
            "count": 0,
            "data": [],
            "message": "MongoDB is unavailable; alert history is not stored.",
        })

    try:
        records = list(
            alerts_collection.find(
                {"user_id": authenticated_user_id()},
                {"_id": 0, "user_id": 0},
            ).sort("created_at", -1)
            .limit(100)
        )

        for record in records:
            record["created_at"] = serialize_timestamp(
                record.get("created_at")
            )

        return jsonify({
            "status": "success",
            "count": len(records),
            "data": records,
        })
    except Exception as exc:
        return json_error("Unable to load alert history", exc)



# ============================================================
# PowerSense AI Chat Assistant
# ============================================================

@app.route("/api/chat", methods=["POST"])
@login_required
def ai_chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    if not message:
        return json_error("Please enter a message.", status_code=400)
    if len(message) > 500:
        return json_error("Message is too long (max 500 characters).", status_code=400)

    user_id = authenticated_user_id()
    q = message.lower()

    # Gather live context safely
    latest = None
    reading_source = None
    try:
        latest, reading_source = get_latest_reading(user_id)
    except Exception:
        latest = None

    appliances = get_appliance_summary(user_id)
    on_devices = [a for a in appliances if a.get("is_on")]
    total_watts = round(sum(float(a.get("power_watts", 0.0)) for a in appliances), 1)
    settings = get_settings()

    predicted_kwh = None
    anomaly_detected = None
    anomaly_msg = None
    if user_id == "demo":
        try:
            predicted_kwh = round(get_forecast_prediction(), 2)
        except Exception:
            pass
        try:
            anomaly_detected, anomaly_msg = get_anomaly_result()
        except Exception:
            pass

    replies = []

    if any(w in q for w in ("hello", "hi", "hey", "help", "what can you do")):
        replies.append(
            "Hi! I'm your PowerSense AI Assistant. Ask me about:\n"
            "• Live readings (voltage, current, power, energy)\n"
            "• Active devices & estimated wattage\n"
            "• Energy forecast & anomaly status\n"
            "• Alerts, thresholds & energy-saving tips"
        )

    if any(w in q for w in ("summary", "status", "overview", "today", "reading", "voltage", "current", "power", "kwh", "energy")):
        if latest is not None:
            v = number_from_row(latest, "Voltage")
            c = number_from_row(latest, "Global_intensity")
            p = number_from_row(latest, "Global_active_power")
            e = number_from_row(latest, "energy_kwh")
            replies.append(
                f"Live reading ({reading_source}): Voltage {v:.1f} V, Current {c:.2f} A, "
                f"Active Power {p:.3f} kW, Energy {e:.4f} kWh."
            )
        else:
            replies.append("No personal meter readings are recorded for your account yet.")

    if any(w in q for w in ("device", "appliance", "toggle", "light", "fan", "tv", "fridge", "ac", "load", "watt")):
        if on_devices:
            names = ", ".join(f"{d['appliance_name']} ({d['power_watts']} W)" for d in on_devices)
            replies.append(
                f"{len(on_devices)} of {len(appliances)} devices are ON: {names}. "
                f"Total simulated load is {total_watts} W ({total_watts / 1000:.3f} kWh/hr)."
            )
        else:
            replies.append("All simulated appliances are currently switched OFF (0 W load).")

    if any(w in q for w in ("forecast", "predict", "tomorrow", "future")):
        if predicted_kwh is not None:
            status = "above" if predicted_kwh > settings["forecast_threshold"] else "within"
            replies.append(
                f"Predicted energy usage is {predicted_kwh} kWh, which is {status} "
                f"your forecast threshold of {settings['forecast_threshold']} kWh."
            )
        else:
            replies.append("Personal forecasting needs your own meter readings first (currently available on the Demo account).")

    if any(w in q for w in ("alert", "warning", "critical", "anomaly", "unusual", "threshold")):
        triggered = []
        if latest is not None:
            cur = float(latest["Global_intensity"])
            en = float(latest["energy_kwh"])
            if settings["over_current_alerts"] and cur > settings["current_threshold"]:
                triggered.append(f"Over-current: {cur:.2f} A > {settings['current_threshold']} A")
            if settings["high_energy_alerts"] and en > settings["high_energy_threshold"]:
                triggered.append(f"High energy: {en:.2f} kWh > {settings['high_energy_threshold']} kWh")
        if anomaly_detected:
            triggered.append(f"Anomaly: {anomaly_msg}")
        if predicted_kwh is not None and settings["forecast_alerts"] and predicted_kwh > settings["forecast_threshold"]:
            triggered.append(f"Forecast: {predicted_kwh} kWh > {settings['forecast_threshold']} kWh")

        if triggered:
            replies.append("Active alerts: " + "; ".join(triggered) + ".")
        else:
            replies.append(
                f"No active alerts right now. Current thresholds: {settings['current_threshold']} A, "
                f"{settings['high_energy_threshold']} kWh energy, {settings['forecast_threshold']} kWh forecast."
            )

    if any(w in q for w in ("save", "tip", "reduce", "bill", "cost", "money")):
        controllable = [d for d in on_devices if d["appliance_id"] != "fridge"]
        if controllable:
            top = max(controllable, key=lambda d: float(d.get("power_watts", 0.0)))
            monthly_save_kwh = round((float(top["rated_power_watts"]) / 1000.0) * 30.0, 2)
            replies.append(
                f"Tip: {top['appliance_name']} is your highest-draw active controllable device ({top['power_watts']} W). "
                f"Cutting its runtime by 1 hr/day saves ~{monthly_save_kwh} kWh/month (about ₹{monthly_save_kwh * 7:.0f} at ₹7/kWh)."
            )
        else:
            replies.append("Great job—no high-draw controllable appliances are currently running. Keep idle standby loads switched off!")

    if not replies:
        replies.append(
            f"Right now you have {len(on_devices)} active devices drawing {total_watts} W"
            + (f" and predicted usage of {predicted_kwh} kWh." if predicted_kwh is not None else ".")
            + " Try asking about 'summary', 'devices', 'alerts', 'forecast', or 'tips'."
        )

    reply_text = "\n\n".join(replies)
    now_dt = datetime.now(timezone.utc)

    if db is not None and user_id:
        try:
            chat_col = db["chat_history"]
            chat_col.insert_many([
                {"user_id": str(user_id), "sender": "user", "text": message, "timestamp": now_dt},
                {"user_id": str(user_id), "sender": "bot", "text": reply_text, "timestamp": now_dt + timedelta(milliseconds=1)},
            ])
        except PyMongoError as exc:
            app.logger.warning("Could not persist chat message: %s", exc)

    return jsonify({
        "status": "success",
        "reply": reply_text,
        "timestamp": now_dt.isoformat(),
    }), 200


@app.route("/api/chat/history", methods=["GET", "DELETE"])
@login_required
def chat_history():
    user_id = str(authenticated_user_id())
    ensure_mongodb_connected()
    if db is None:
        return jsonify({"status": "success", "messages": [], "source": "local_only"}), 200

    chat_col = db["chat_history"]
    try:
        if request.method == "DELETE":
            chat_col.delete_many({"user_id": user_id})
            return jsonify({"status": "success", "message": "Chat history cleared."}), 200

        docs = list(
            chat_col.find({"user_id": user_id}, {"_id": 0, "sender": 1, "text": 1, "timestamp": 1})
            .sort("timestamp", -1)
            .limit(60)
        )
        docs.reverse()
        for d in docs:
            d["timestamp"] = serialize_timestamp(d.get("timestamp"))
        return jsonify({"status": "success", "messages": docs, "source": "mongodb"}), 200
    except PyMongoError as exc:
        _reset_mongo_globals(str(exc))
        return jsonify({"status": "success", "messages": [], "source": "local_only"}), 200


# ============================================================
# Run the Flask server LAST
# ============================================================

if __name__ == "__main__":
    print("=" * 55)
    print("PowerSense AI backend")
    print("Base URL: http://127.0.0.1:5000")
    print("Health:   http://127.0.0.1:5000/api/health")
    print("=" * 55)

    start_appliance_simulation()
    app.run(
    host="0.0.0.0",
    port=5000,
    debug=True, use_reloader=False)
