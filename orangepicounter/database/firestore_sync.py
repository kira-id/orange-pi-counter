import time
from datetime import datetime
from typing import Union
from sqlalchemy import create_engine, MetaData, Table, select, func, and_, text, inspect, Column, DateTime, Integer, Boolean
import requests
import logging

from orangepicounter.config import Config
from orangepicounter.utils import MetricType

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("FirestoreSync")

engine = create_engine(Config.DATABASE_URL)
metadata = MetaData()

class FirestoreSync:
    def __init__(self):
        self.base_url = f"https://firestore.googleapis.com/v1/projects/{Config.FIREBASE_PROJECT_ID}/databases/(default)/documents"
        self.inspector = inspect(engine)

    def _firestore_timestamp(self, dt: datetime) -> dict:
        return {"timestampValue": dt.isoformat() + "Z"}
    
    def _send_single(self, camera_id: str, metric: str, division: str, item: dict) -> bool:
        """Send a single document to Firestore"""
        doc_path = f"{self.base_url}/cameras/{camera_id}/{metric}.{division}"
        
        payload = {
            "fields": {
                "time": self._firestore_timestamp(item["time"]),
                "value": {"integerValue": str(item["value"])},
                "hash": {"stringValue": f"{camera_id}busraisthebest"}
            }
        }

        try:
            response = requests.post(
                doc_path,
                json=payload
            )
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Firestore error: {str(e)}")
            return False

    def _create_aggregation_table(self, table_name: str):
        """Create an aggregation table if it doesn't exist"""
        if not self.inspector.has_table(table_name):
            logger.info(f"Creating aggregation table {table_name}")
            table = Table(
                table_name,
                metadata,
                Column('time', DateTime, primary_key=True),
                Column('value', Integer),
                Column('synced', Boolean, default=False)
            )
            table.create(engine, checkfirst=True)

    def _aggregate_data(self, camera_id: str, metric: Union[str, MetricType], 
                       source_div: str, target_div: str) -> bool:
        """Aggregate and sync data while storing in MySQL"""
        metric_str = metric.value if isinstance(metric, MetricType) else metric
        table_name = f"{metric_str}_{source_div}_{camera_id}"
        
        if not self.inspector.has_table(table_name):
            return True
            
        source_table = Table(table_name, metadata, autoload_with=engine)
        trunc_expr = func.date_format(source_table.c.time, self._get_sql_time_format(target_div))
        current_window = func.date_format(func.now(), self._get_sql_time_format(target_div))

        with engine.begin() as conn:
            query = select(
                trunc_expr.label("time_window"),
                func.sum(source_table.c.value).label("total_value")
            ).where(
                and_(
                    source_table.c.synced == 0,
                    trunc_expr < current_window
                )
            ).group_by(trunc_expr)

            results = conn.execute(query).fetchall()
            
            if not results:
                return True

            successful_windows = []
            target_table_name = f"{metric_str}_{target_div}_{camera_id}"
            self._create_aggregation_table(target_table_name)
            target_table = Table(target_table_name, metadata, autoload_with=engine)

            for row in results:
                try:
                    parsed_time = datetime.strptime(row.time_window, self._get_time_format_string(target_div))
                    
                    # Insert into target table
                    insert_stmt = target_table.insert().prefix_with("IGNORE").values(
                        time=parsed_time,
                        value=row.total_value,
                        synced=0
                    )
                    conn.execute(insert_stmt)
                    
                    # Send to Firestore only if not current window
                    item = {"time": parsed_time, "value": row.total_value}
                    if self._send_single(camera_id, metric_str, target_div, item):
                        successful_windows.append(row.time_window)
                        
                except Exception as e:
                    logger.error(f"Processing error: {str(e)}")

            # Update synced status for successful windows
            if successful_windows:
                conn.execute(
                    source_table.update()
                    .where(trunc_expr.in_(successful_windows))
                    .values(synced=1)
                )
                
            return len(successful_windows) > 0

    def _get_sql_time_format(self, division: str) -> str:
        formats = {
            "second": "%Y-%m-%d %H:%i:%S",
            "minute": "%Y-%m-%d %H:%i:00",
            "hour": "%Y-%m-%d %H:00:00",
            "day": "%Y-%m-%d 00:00:00",
            "month": "%Y-%m-01 00:00:00"
        }
        return formats[division]

    def _get_time_format_string(self, division: str) -> str:
        formats = {
            "second": "%Y-%m-%d %H:%M:%S",
            "minute": "%Y-%m-%d %H:%M:00",
            "hour": "%Y-%m-%d %H:00:00",
            "day": "%Y-%m-%d 00:00:00",
            "month": "%Y-%m-01 00:00:00"
        }
        return formats[division]

    def sync_camera(self, camera_id: str):
        """Process all metrics for a camera"""
        for i in range(len(Config.TIME_UNITS)-1):
            source_div = Config.TIME_UNITS[i]
            target_div = Config.TIME_UNITS[i+1]
            
            for metric in MetricType:
                self._aggregate_data(camera_id, metric, source_div, target_div)

    def sync_all(self):
        """Main synchronization loop"""
        while True:
            logger.info("Starting sync cycle...")
            try:
                cameras = set()
                with engine.connect() as conn:
                    for metric in MetricType:
                        result = conn.execute(text(
                            f"SHOW TABLES LIKE '{metric.value}_second_%'"
                        ))
                        for (table_name,) in result:
                            camera_id = table_name.split('_second_')[1]
                            cameras.add(camera_id)
                
                for camera_id in cameras:
                    self.sync_camera(camera_id)
                    
            except Exception as e:
                logger.error(f"Sync error: {str(e)}", exc_info=True)
            finally:
                time.sleep(Config.SYNC_INTERVAL)

if __name__ == "__main__":
    sync = FirestoreSync()
    sync.sync_all()
