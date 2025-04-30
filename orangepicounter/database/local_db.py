from datetime import timezone, datetime, timezone
import base64
import time
from sqlalchemy import (
    create_engine, MetaData, Table,
    Column, Integer, DateTime, select, and_
)
from sqlalchemy.engine import Engine
from typing import List, Dict, Union
from typing import Optional, Tuple

from orangepicounter.utils import MetricType
from orangepicounter.config import Config
from orangepicounter.helpers.storage import PersistentStorage

# Engine & metadata
engine: Engine = create_engine(Config.DATABASE_URL)
storage = PersistentStorage(ram=True)

metadata = MetaData()

# Table structure
def _table_for(camera_id: str, metric: str, division: str):
    return Table(
        f"{metric}_{division}_{camera_id}", metadata,
        Column("id", Integer, primary_key=True),
        Column("time", DateTime, nullable=False),
        Column("value", Integer, nullable=False),
        Column("synced", Integer, default=0, nullable=False),
        extend_existing=True
    )

# Insert functions, remember time is in utc!
def insert_count(camera_id: str, metric: Union[str, MetricType], division: str, time: datetime, value: int):
    """Insert count data for a specific metric and time division"""
    # Handle both string and MetricType input
    metric_str = metric.value if isinstance(metric, MetricType) else metric
    
    if division not in Config.TIME_UNITS:
        raise ValueError(f"Invalid division. Must be one of {Config.TIME_UNITS}")
    if metric_str not in [m.value for m in MetricType]:
        raise ValueError(f"Invalid metric. Must be one of {[m.value for m in MetricType]}")

    tbl = _table_for(camera_id, metric_str, division)
    with engine.begin() as conn:
        conn.execute(tbl.insert().values(
            time=time.astimezone(timezone.utc),
            value=value,
            synced=0
        ))

# Get functions
def get_counts(camera_id: str, metric: Union[str, MetricType], division: str, 
              start_time: datetime, end_time: datetime) -> List[Dict]:
    """Get counts for a specific metric and time range"""
    metric_str = metric.value if isinstance(metric, MetricType) else metric
    tbl = _table_for(camera_id, metric_str, division)
    with engine.connect() as conn:
        result = conn.execute(
            select(tbl.c.time, tbl.c.value)
            .where(and_(tbl.c.time >= start_time, tbl.c.time < end_time))
        )
        return [{
            "time": row.time.replace(tzinfo=timezone.utc).isoformat(), 
            "value": row.value
        } for row in result]

def get_available_divisions(camera_id: str, metric: Union[str, MetricType]) -> List[str]:
    """Get available time divisions for a specific metric"""
    metric_str = metric.value if isinstance(metric, MetricType) else metric
    divisions = []
    with engine.connect() as conn:
        for unit in Config.TIME_UNITS:
            if engine.dialect.has_table(conn, f"{metric_str}_{unit}_{camera_id}"):
                divisions.append(unit)
    return sorted(divisions, key=lambda x: Config.TIME_UNITS.index(x))

# Table initialization
def init_tables(camera_id: str):
    """Initialize all tables for a camera"""
    for metric in MetricType:
        for division in Config.TIME_UNITS:
            _table_for(camera_id, metric.value, division)
    metadata.create_all(engine)

def set_pause(
    camera_name: str,
    value: bool,
):
    storage.set(f"{camera_name}_pause", int(value))

def get_pause(camera_name: str) -> bool:
    return bool(storage.get(f"{camera_name}_pause") or False)

def set_movement(
    camera_name: str,
    value: bool,
):
    storage.set(f"{camera_name}_movement", int(value))

def get_movement(camera_name: str) -> bool:
    return bool(storage.get(f"{camera_name}_movement"))

def set_suspicious(
    camera_name: str,
    value: bool,
):
    storage.set(f"{camera_name}_suspicious", int(value))

def get_suspicious(camera_name: str) -> bool:
    return bool(storage.get(f"{camera_name}_suspicious"))

def set_shouldvisualize(
    camera_name: str,
    value: bool,
):
    storage.set(f"{camera_name}_shouldvisualize", int(value))

def get_shouldvisualize(camera_name: str) -> bool:
    return bool(storage.get(f"{camera_name}_shouldvisualize"))

def set_heartbeat_camera(
    camera_name: str
):
    storage.set(f"{camera_name}_heartbeatcamera", time.time())

def get_heartbeat_camera(camera_name: str) -> float:
    return float(storage.get(f"{camera_name}_heartbeatcamera") or -1.0)

def set_debugframe(
    camera_name: str,
    timestamp: datetime,
    frame: str
):
    storage.set(
        f"{camera_name}_debugframe",
        {
            "timestamp": timestamp.isoformat(),
            "value": frame
        }
    )

def get_debugframe(camera_name: str):
    """
    Returns a tuple of (frame, timestamp), or None if not found.
    """
    rec = storage.get(f"{camera_name}_debugframe")
    if not rec or "value" not in rec:
        return None

    b64_str = rec["value"]
    timestamp = rec.get("timestamp")

    return timestamp, b64_str

def set_visualize_file(
    camera_name: str,
    value: bool,
):
    storage.set(f"{camera_name}_visualize_file", int(value))

def get_visualize_file(camera_name: str) -> bool:
    return bool(storage.get(f"{camera_name}_visualize_file"))


# Example usage
if __name__ == "__main__":
    pass

    # # Initialize tables for a camera
    # init_tables("camera_123")

    # # Example inserts
    # now = datetime.now()
    
    # # Using MetricType enum
    # insert_count("camera_123", MetricType.MOVING, "second", now, 15)
    # insert_count("camera_123", MetricType.ENTRY, "second", now, 1)
    
    # # Using string values
    # insert_count("camera_123", "exit", "second", now, 2)
    # insert_count("camera_123", "suspicious", "minute", now, 0)
    
    # # Query example
    # counts = get_counts("camera_123", MetricType.MOVING, "second", 
    #                    now - timedelta(hours=1), now)
    # print(f"Movement counts: {counts}")

    # # Get available divisions
    # divisions = get_available_divisions("camera_123", "entry")
    # print(f"Available divisions for entry: {divisions}")
