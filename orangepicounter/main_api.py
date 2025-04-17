from collections import defaultdict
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
    # Ensure all tables for this camera exist
    init_tables(camera_id)


def _get_metric_counts(
    camera_id: str,
    metric: MetricType,
    division: str,
    start_time: datetime,
    end_time: datetime,
) -> List[Dict]:
    _ensure_camera(camera_id)
    counts = get_counts(camera_id, metric, division, start_time, end_time)
    if not counts:
        raise HTTPException(status_code=404, detail=f"No {metric.value} counts found")
    return counts


def _aggregate_metric_counts(
    metric: MetricType,
    division: str,
    start_time: datetime,
    end_time: datetime,
) -> List[Dict]:
    aggregated = defaultdict(int)
    camera_ids = [device[1] for device in get_devices()]
    for camera_id in camera_ids:
        _ensure_camera(camera_id)
        counts = get_counts(camera_id, metric, division, start_time, end_time)
        if not counts:
            continue
        for entry in counts:
            time = entry['time']
            aggregated[time] += entry['count']
    sorted_entries = sorted(
        [{'time': time, 'count': count} for time, count in aggregated.items()],
        key=lambda x: x['time'],
    )
    return sorted_entries

# Health check / demo
@app.get("/hello")
def hello_world() -> Dict[str, str]:
    return {"value": "world"}

# Per-camera metric endpoints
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
def exit_counts(
    camera_id: str = Query(..., description="Camera ID"),
    division: str = Query(..., description="Time unit"),
    start_time: datetime = Query(..., description="ISO start timestamp"),
    end_time: datetime = Query(..., description="ISO end timestamp"),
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

# Reset endpoints
@app.get("/reset")
def reset_counts(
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
    insert_count(camera_id, MetricType.RESET, division, time, 0)
    return {
        "message": "Reset recorded",
        "camera_id": camera_id,
        "metric": MetricType.RESET.value,
        "division": division,
        "time": time,
        "value": 0,
    }

# Camera naming
@app.post("/camera_name")
def set_camera_name(
    camera_id: str = Form(...),
    new_camera_name: str = Form(...),
) -> Dict[str, str]:
    storage.set(f"name_of_{camera_id}", new_camera_name)
    return {"message": "Name stored"}

@app.get("/camera_name/{camera_id}")
def get_camera_name(camera_id: str) -> Dict[str, str]:
    value = storage.get(f"name_of_{camera_id}")
    if value is None:
        raise HTTPException(status_code=404, detail=f"No name found for camera '{camera_id}'")
    return {"name": value}

# Device listing
@app.get("/devices")
def get_local_devices() -> List[str]:
    return [device[1] for device in get_devices()]

# Pause/resume storage flag
@app.post("/pause")
def set_pause() -> Dict[str, str]:
    storage.set("is_paused", "true")
    return {"message": "Now paused"}

@app.post("/resume")
def set_resume() -> Dict[str, str]:
    storage.set("is_paused", "false")
    return {"message": "Now resumed"}

# Aggregate endpoints across all cameras
@app.get("/aggregate/entry")
def aggregate_entry(
    division: str = Query(..., description="Time unit (e.g. 'second','minute')"),
    start_time: datetime = Query(..., description="ISO start timestamp"),
    end_time: datetime = Query(..., description="ISO end timestamp"),
) -> List[Dict]:
    return _aggregate_metric_counts(MetricType.ENTRY, division, start_time, end_time)

@app.get("/aggregate/exit")
def aggregate_exit(
    division: str = Query(..., description="Time unit (e.g. 'second','minute')"),
    start_time: datetime = Query(..., description="ISO start timestamp"),
    end_time: datetime = Query(..., description="ISO end timestamp"),
) -> List[Dict]:
    return _aggregate_metric_counts(MetricType.EXIT, division, start_time, end_time)

@app.get("/aggregate/moving")
def aggregate_moving(
    division: str = Query(..., description="Time unit (e.g. 'second','minute')"),
    start_time: datetime = Query(..., description="ISO start timestamp"),
    end_time: datetime = Query(..., description="ISO end timestamp"),
) -> List[Dict]:
    return _aggregate_metric_counts(MetricType.MOVING, division, start_time, end_time)

@app.get("/aggregate/suspicious")
def aggregate_suspicious(
    division: str = Query(..., description="Time unit (e.g. 'second','minute')"),
    start_time: datetime = Query(..., description="ISO start timestamp"),
    end_time: datetime = Query(..., description="ISO end timestamp"),
) -> List[Dict]:
    return _aggregate_metric_counts(MetricType.SUSPICIOUS, division, start_time, end_time)
