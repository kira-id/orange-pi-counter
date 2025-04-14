from fastapi import FastAPI, Query, Form, HTTPException
from datetime import datetime
from typing import Dict, List

from orangepicounter.utils import MetricType
from orangepicounter.database.mysql_db import (
    init_tables,
    insert_count,
    get_counts,
)
from orangepicounter.helpers.storage import PersistentStorage
from orangepicounter.helpers.router_devices import get_devices


app = FastAPI()
storage = PersistentStorage()

def _ensure_camera(camera_id: str):
    # make sure all tables for this camera exist
    init_tables(camera_id)

def _get_metric_counts(camera_id: str, metric: MetricType, division: str,
                       start_time: datetime, end_time: datetime) -> List[Dict]:
    _ensure_camera(camera_id)
    counts = get_counts(camera_id, metric, division, start_time, end_time)
    if not counts:
        raise HTTPException(status_code=404, detail=f"No {metric.value} counts found")
    return counts

@app.get("/entry")
def entry(
    camera_id: str = Query(..., description="Camera ID"),
    division: str = Query(..., description="Time unit (e.g. 'second','minute')"),
    start_time: datetime = Query(..., description="ISO start timestamp"),
    end_time: datetime = Query(..., description="ISO end timestamp"),
) -> Dict:
    counts = _get_metric_counts(camera_id, MetricType.ENTRY, division, start_time, end_time)
    return {
        "camera_id": camera_id,
        "metric": MetricType.ENTRY.value,
        "division": division,
        "counts": counts,
    }

@app.get("/exit")
def exit(
    camera_id: str = Query(...),
    division: str = Query(...),
    start_time: datetime = Query(...),
    end_time: datetime = Query(...),
) -> Dict:
    counts = _get_metric_counts(camera_id, MetricType.EXIT, division, start_time, end_time)
    return {
        "camera_id": camera_id,
        "metric": MetricType.EXIT.value,
        "division": division,
        "counts": counts,
    }

@app.get("/moving")
def moving(
    camera_id: str = Query(...),
    division: str = Query(...),
    start_time: datetime = Query(...),
    end_time: datetime = Query(...),
) -> Dict:
    counts = _get_metric_counts(camera_id, MetricType.MOVING, division, start_time, end_time)
    return {
        "camera_id": camera_id,
        "metric": MetricType.MOVING.value,
        "division": division,
        "counts": counts,
    }

@app.get("/suspicious")
def suspicious(
    camera_id: str = Query(...),
    division: str = Query(...),
    start_time: datetime = Query(...),
    end_time: datetime = Query(...),
) -> Dict:
    counts = _get_metric_counts(camera_id, MetricType.SUSPICIOUS, division, start_time, end_time)
    return {
        "camera_id": camera_id,
        "metric": MetricType.SUSPICIOUS.value,
        "division": division,
        "counts": counts,
    }

@app.get("/reset")
def reset(
    camera_id: str = Query(...),
    division: str = Query(...),
    start_time: datetime = Query(...),
    end_time: datetime = Query(...),
) -> Dict:
    counts = _get_metric_counts(camera_id, MetricType.RESET, division, start_time, end_time)
    return {
        "camera_id": camera_id,
        "metric": MetricType.RESET.value,
        "division": division,
        "counts": counts,
    }

@app.post("/set_reset")
def set_reset(
    camera_id: str = Form(..., description="Camera ID"),
    division: str = Form(..., description="Time unit"),
    time: datetime = Form(..., description="ISO timestamp for the reset"),
) -> Dict:
    _ensure_camera(camera_id)
    # record a zero-value reset event
    insert_count(camera_id, MetricType.RESET, division, time, 0)
    return {
        "message": "Reset recorded",
        "camera_id": camera_id,
        "metric": MetricType.RESET.value,
        "division": division,
        "time": time,
        "value": 0,
    }

# New key-value endpoints
@app.post("/camera_name")
def set_camera_name(camera_id: str, new_camera_name: str) -> Dict[str, str]:
    """
    Store an arbitrary JSON-serializable value under a given key.
    """
    storage.set("name_of_" + camera_id, new_camera_name)
    return {"message": "Name stored"}

@app.get("/camera_name/{camera_id}")
def get_camera_name(camera_id: str) -> Dict[str, str]:
    """
    Retrieve a stored value by key. Returns 404 if not found.
    """
    value = storage.get("name_of_" + camera_id)
    if value is None:
        raise HTTPException(status_code=404, detail=f"No value found for key '{key}'")
    return {"name": value}

@app.get("/devices")
def get_local_devices() -> List[str]:
    devices = []
    for devcie in get_devices():
        devices.append(devcie[1])

    return devices
