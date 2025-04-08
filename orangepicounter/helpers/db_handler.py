import socket, os
from datetime import datetime
from sqlalchemy import (
    create_engine, MetaData, Table,
    Column, String, Integer, DateTime
)
from sqlalchemy.engine import Engine
from firebase_admin import credentials, firestore, initialize_app
import firebase_admin

# ——— Configuration ———
DATABASE_URL = "mysql+pymysql://samuelkk:samuelkk_2025@localhost/waletani"
FIREBASE_CREDENTIALS_PATH = "./waletani-ceklok-69f347475070.json"
CAMERA_COLLECTION = "cameras"

# ——— Engine & metadata ———
engine: Engine = create_engine(DATABASE_URL)
metadata = MetaData()

# ——— Firestore client (lazy init) ———
firestore_db = None

def is_connected(host="8.8.8.8", port=53, timeout=3) -> bool:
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

def should_use_firestore() -> bool:
    return is_connected() and firestore_db is not None

# ——— Dynamic table factories ———
def _table_for(camera_id: str, base_name: str):
    """
    Returns a SQLAlchemy Table named f"{base_name}_{camera_id}".
    """
    tbl = Table(
        f"{base_name}_{camera_id}", metadata,
        Column("id",        Integer,   primary_key=True),
        Column("division",  String(255), nullable=False),
        Column("time_start",DateTime,   nullable=False),
        Column("time_end",  DateTime,   nullable=False),
        Column("value",     Integer,    nullable=False),
        extend_existing=True
    )
    return tbl

def count_in_table(camera_id):   return _table_for(camera_id, "count_in")
def count_out_table(camera_id):  return _table_for(camera_id, "count_out")
def movement_table(camera_id):   return _table_for(camera_id, "movement")
def reset_table(camera_id):      return _table_for(camera_id, "reset_counts")


# ——— Initialization ———
def connect_db(camera_id: str):
    """
    Initializes tables for a specific camera_id.
    Must be called once before inserting or querying.
    """
    # Define all camera-specific tables
    count_in_table(camera_id)
    count_out_table(camera_id)
    movement_table(camera_id)
    reset_table(camera_id)

    # Now that they're added to metadata, create them
    metadata.create_all(engine)

    # Init Firestore if online
    if is_connected():
        init_firestore()


# ——— Insert functions ———
def insert_count_in(camera_id: str, division: str,
                    time_start: datetime, time_end: datetime,
                    value: int):
    tbl = count_in_table(camera_id)
    with engine.begin() as conn:
        conn.execute(tbl.insert().values(
            division=division,
            time_start=time_start,
            time_end=time_end,
            value=value
        ))
    if should_use_firestore():
        firestore_db \
            .collection(CAMERA_COLLECTION) \
            .document(camera_id) \
            .collection("count_in") \
            .add({
                "division":   division,
                "time_start": time_start.isoformat(),
                "time_end":   time_end.isoformat(),
                "value":      value
            })

def insert_count_out(camera_id: str, division: str,
                     time_start: datetime, time_end: datetime,
                     value: int):
    tbl = count_out_table(camera_id)
    with engine.begin() as conn:
        conn.execute(tbl.insert().values(
            division=division,
            time_start=time_start,
            time_end=time_end,
            value=value
        ))
    if should_use_firestore():
        firestore_db \
            .collection(CAMERA_COLLECTION) \
            .document(camera_id) \
            .collection("count_out") \
            .add({
                "division":   division,
                "time_start": time_start.isoformat(),
                "time_end":   time_end.isoformat(),
                "value":      value
            })

def insert_movement(camera_id: str, division: str,
                    time_start: datetime, time_end: datetime,
                    movement_value: int):
    tbl = movement_table(camera_id)
    with engine.begin() as conn:
        conn.execute(tbl.insert().values(
            division=division,
            time_start=time_start,
            time_end=time_end,
            value=movement_value
        ))
    if should_use_firestore():
        firestore_db \
            .collection(CAMERA_COLLECTION) \
            .document(camera_id) \
            .collection("movements") \
            .add({
                "division":     division,
                "time_start":   time_start.isoformat(),
                "time_end":     time_end.isoformat(),
                "movement_value": movement_value
            })

def insert_reset_count(camera_id: str, division: str,
                       time_start: datetime, time_end: datetime):
    tbl = reset_table(camera_id)
    with engine.begin() as conn:
        conn.execute(tbl.insert().values(
            division=division,
            time_start=time_start,
            time_end=time_end,
            value=0
        ))
    if should_use_firestore():
        firestore_db \
            .collection(CAMERA_COLLECTION) \
            .document(camera_id) \
            .collection("reset_counts") \
            .add({
                "division":     division,
                "time_start":   time_start.isoformat(),
                "time_end":     time_end.isoformat(),
                "reset_count":  0
            })


if __name__ == "__main__":
    # Create any missing tables in your MySQL DB
    connect_db("camera_123")
    insert_movement("camera_123", "north", datetime.now(), datetime.now(), 42)
