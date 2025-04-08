import socket
from sqlalchemy import create_engine, MetaData, Table, Column, String, Integer
from databases import Database
from firebase_admin import credentials, firestore, initialize_app
import firebase_admin
import os

# MySQL
DATABASE_URL = "mysql+pymysql://samuelkk:samuelkk_2025@localhost/waletani"
database = Database(DATABASE_URL)
engine = create_engine(DATABASE_URL)
metadata = MetaData()

# Firestore
FIREBASE_CREDENTIALS_PATH = "path/to/your/firebase-service-account-key.json"
CAMERA_ID = "camera_123"

firestore_db = None

def is_connected(host="8.8.8.8", port=53, timeout=3):
    """Check internet connectivity."""
    try:
        socket.setdefaulttimeout(timeout)
        socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect((host, port))
        return True
    except socket.error:
        return False

def init_firestore():
    global firestore_db
    if not firebase_admin._apps and os.path.exists(FIREBASE_CREDENTIALS_PATH):
        cred = credentials.Certificate(FIREBASE_CREDENTIALS_PATH)
        initialize_app(cred)
    firestore_db = firestore.client()

def should_use_firestore():
    return is_connected() and firestore_db is not None

# Define tables
count_in = Table("count_in", metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("value", Integer),
)

count_out = Table("count_out", metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("value", Integer),
)

movement = Table("movement", metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("movement_value", Integer),
)

reset_counts = Table("reset_counts", metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("reset_count", Integer),
)

# DB Helpers
async def connect_db():
    await database.connect()
    metadata.create_all(engine)
    if is_connected():
        init_firestore()

async def disconnect_db():
    await database.disconnect()

async def insert_movement(division: str, time_range: str, value: int):
    query = movement.insert().values(division=division, time_range=time_range, movement_value=value)
    await database.execute(query)
    if should_use_firestore():
        firestore_db.collection(f"{CAMERA_ID}/movements").add({
            "division": division,
            "time_range": time_range,
            "movement_value": value
        })

async def insert_reset_count(division: str, time_range: str):
    reset_value = 0
    query = reset_counts.insert().values(division=division, time_range=time_range, reset_count=reset_value)
    await database.execute(query)
    if should_use_firestore():
        firestore_db.collection(f"{CAMERA_ID}/reset_counts").add({
            "division": division,
            "time_range": time_range,
            "reset_count": reset_value
        })

# You can also create fetch functions if needed
