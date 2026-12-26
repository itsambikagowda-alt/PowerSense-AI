
import os
import ssl
import certifi
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(".env")

uri = os.getenv("MONGO_URI")

if not uri:
    print("MONGO_URI not found. Check backend/.env")
    raise SystemExit(1)

client = MongoClient(
    uri,
    tls=True,
    tlsCAFile=certifi.where(),
    serverSelectionTimeoutMS=15000,
    connectTimeoutMS=10000,
)

try:
    print("OpenSSL:", ssl.OPENSSL_VERSION)
    print("Testing MongoDB connection...")
    print(client.admin.command("ping"))
    print("MongoDB connected successfully!")
except Exception as exc:
    print(type(exc).__name__, exc)
finally:
    client.close()
