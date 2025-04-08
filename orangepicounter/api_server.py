from fastapi import FastAPI, Query, Form, HTTPException
from databases import Database
from sqlalchemy import create_engine, MetaData, Table, Column, String, Integer
import firebase_admin
from firebase_admin import credentials, firestore

# MySQL database URL
DATABASE_URL = "mysql+pymysql://samuelkk:samuelkk_2025@localhost/waletani"  # Replace with your MySQL credentials

# Firebase initialization
FIREBASE_CREDENTIALS_PATH = "path/to/your/firebase-service-account-key.json"
CAMERA_ID = "camera_123"  # Constant camera ID (replace with your actual camera ID)
cred = credentials.Certificate(FIREBASE_CREDENTIALS_PATH)
firebase_admin.initialize_app(cred)

# Firestore client
firestore_db = firestore.client()

# FastAPI app
app = FastAPI()

# Database instance
database = Database(DATABASE_URL)

# SQLAlchemy table definitions
metadata = MetaData()

count_in = Table(
    "count_in",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("value", Integer),
)

count_out = Table(
    "count_out",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("value", Integer),
)

movement = Table(
    "movement",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("movement_value", Integer),
)

reset_counts = Table(
    "reset_counts",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("division", String),
    Column("time_range", String),
    Column("reset_count", Integer),
)

# Startup and shutdown events
@app.on_event("startup")
async def startup():
    await database.connect()
    # Create tables if they don't exist
    engine = create_engine(DATABASE_URL)
    metadata.create_all(engine)

@app.on_event("shutdown")
async def shutdown():
    await database.disconnect()

# Read count_in
@app.get("/get_in")
async def get_in(division: str = Query(...), time_range: str = Query(...)):
    query = count_in.select().where(
        (count_in.c.division == division) & (count_in.c.time_range == time_range)
    )
    result = await database.fetch_one(query)
    if result:
        return {"division": result["division"], "time_range": result["time_range"], "value": result["value"]}
    raise HTTPException(status_code=404, detail="Count in data not found")

# Read count_out
@app.get("/get_out")
async def get_out(division: str = Query(...), time_range: str = Query(...)):
    query = count_out.select().where(
        (count_out.c.division == division) & (count_out.c.time_range == time_range)
    )
    result = await database.fetch_one(query)
    if result:
        return {"division": result["division"], "time_range": result["time_range"], "value": result["value"]}
    raise HTTPException(status_code=404, detail="Count out data not found")

# Write movement to MySQL and Firestore
@app.post("/set_movement")
async def set_movement(division: str = Form(...), time_range: str = Form(...), movement_value: int = Form(...)):
    # Write to MySQL
    mysql_query = movement.insert().values(
        division=division,
        time_range=time_range,
        movement_value=movement_value
    )
    await database.execute(mysql_query)

    # Write to Firestore under the camera_id parent
    firestore_db.collection(f"{CAMERA_ID}/movements").add({
        "division": division,
        "time_range": time_range,
        "movement_value": movement_value
    })

    return {"message": "Movement recorded successfully.", "division": division, "time_range": time_range, "movement_value": movement_value}

# Reset count and store in MySQL and Firestore
@app.post("/set_reset_count")
async def set_reset_count(division: str = Form(...), time_range: str = Form(...)):
    # Reset logic (e.g., reset count to 0)
    reset_count_value = 0

    # Write to MySQL
    mysql_query = reset_counts.insert().values(
        division=division,
        time_range=time_range,
        reset_count=reset_count_value
    )
    await database.execute(mysql_query)

    # Write to Firestore under the camera_id parent
    firestore_db.collection(f"{CAMERA_ID}/reset_counts").add({
        "division": division,
        "time_range": time_range,
        "reset_count": reset_count_value
    })

    return {"message": "Count reset successfully.", "division": division, "time_range": time_range, "reset_count": reset_count_value}

# Optional: Read movements from Firestore
@app.get("/get_movements")
async def get_movements():
    movements_ref = firestore_db.collection(f"{CAMERA_ID}/movements")
    docs = movements_ref.stream()  # Fetch all documents in the 'movements' collection

    movements_data = []
    for doc in docs:
        movements_data.append({**doc.to_dict(), "id": doc.id})  # Include document ID

    return {"movements": movements_data}

# Optional: Read reset counts from Firestore
@app.get("/get_reset_counts")
async def get_reset_counts():
    reset_counts_ref = firestore_db.collection(f"{CAMERA_ID}/reset_counts")
    docs = reset_counts_ref.stream()  # Fetch all documents in the 'reset_counts' collection

    reset_counts_data = []
    for doc in docs:
        reset_counts_data.append({**doc.to_dict(), "id": doc.id})  # Include document ID

    return {"reset_counts": reset_counts_data}
