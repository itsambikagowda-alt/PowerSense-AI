import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

mongo_uri = os.getenv("MONGO_URI")
db_name = os.getenv("MONGO_DB_NAME")

print("Connecting to MongoDB...")

client = MongoClient(
    mongo_uri,
    serverSelectionTimeoutMS=10000
)

try:

    client.admin.command("ping")

    print("MongoDB connection successful!")
    print("Database:", db_name)

except Exception as e:

    print("MongoDB connection failed!")
    print("Error:", e)

finally:

    client.close()