import os
import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv()
mongo_uri = os.getenv("MONGO_URI")
db_name = os.getenv("MONGO_DB_NAME")
client = MongoClient(
    mongo_uri,
    serverSelectionTimeoutMS=10000
)
db = client[db_name]
readings_collection = db["readings"]
df = pd.read_csv(
    "dataset/powersense_cleaned.csv",
    parse_dates=["timestamp"]
)
df = df.sort_values("timestamp")
latest_readings = df.tail(20).copy()
documents = []
for _, row in latest_readings.iterrows():
    document = {
        "timestamp": row["timestamp"].to_pydatetime(),
        "Voltage": float(row["Voltage"]),
        "Global_intensity": float(row["Global_intensity"]),
        "Global_active_power": float(row["Global_active_power"]),
        "energy_kwh": float(row["energy_kwh"])
    }
    documents.append(document)
try:
    result = readings_collection.insert_many(documents)
    print("===== MONGODB INSERT SUCCESS =====")
    print("Inserted readings:", len(result.inserted_ids))
except Exception as e:
    print("===== MONGODB INSERT FAILED =====")
    print("Error:", e)
finally:
    client.close()
