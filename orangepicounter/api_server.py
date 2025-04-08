from fastapi import FastAPI, Query, Form, HTTPException
from contextlib import asynccontextmanager
from orangepicounter.helpers.db_handler import (
    database,
    connect_db,
    disconnect_db,
    insert_movement,
    insert_reset_count,
    count_in,
    count_out,
)

app = FastAPI()

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_db()
    yield
    await disconnect_db()

app.router.lifespan_context = lifespan

@app.get("/get_in")
async def get_in(division: str = Query(...), time_range: str = Query(...)):
    query = count_in.select().where((count_in.c.division == division) & (count_in.c.time_range == time_range))
    result = await database.fetch_one(query)
    if result:
        return {"division": result["division"], "time_range": result["time_range"], "value": result["value"]}
    raise HTTPException(status_code=404, detail="Count in data not found")

@app.get("/get_out")
async def get_out(division: str = Query(...), time_range: str = Query(...)):
    query = count_out.select().where((count_out.c.division == division) & (count_out.c.time_range == time_range))
    result = await database.fetch_one(query)
    if result:
        return {"division": result["division"], "time_range": result["time_range"], "value": result["value"]}
    raise HTTPException(status_code=404, detail="Count out data not found")

@app.post("/set_movement")
async def set_movement(division: str = Form(...), time_range: str = Form(...), movement_value: int = Form(...)):
    await insert_movement(division, time_range, movement_value)
    return {"message": "Movement recorded", "division": division, "time_range": time_range, "movement_value": movement_value}

@app.post("/set_reset_count")
async def set_reset_count(division: str = Form(...), time_range: str = Form(...)):
    await insert_reset_count(division, time_range)
    return {"message": "Count reset", "division": division, "time_range": time_range, "reset_count": 0}
