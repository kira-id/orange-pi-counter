#!/usr/bin/env python3
import argparse
import psutil
import schedule
import time
from datetime import datetime, timedelta, timezone
from orangepicounter.database.local_db import delete_old_data
from orangepicounter.utils import MetricType

# Configuration
DISK_PATH = "/"  # Monitor root partition
MAX_USAGE_PERCENT = 80  # Trigger cleanup when usage exceeds this
RETENTION_STEPS = [  # Starting from 10 years back in decreasing order
    3650,  # 10 years
    1825,  # 5 years
    730,   # 2 years
    365,   # 1 year
    180,   # 6 months
    90,    # 3 months
    30,    # 1 month
    14,    # 2 weeks
    7,     # 1 week
    3      # 3 days
]
METRICS = [mt.value for mt in MetricType]  # All metrics to clean

def check_disk_space(camera_id: str):
    usage = psutil.disk_usage(DISK_PATH)
    if usage.percent <= MAX_USAGE_PERCENT:
        return

    print(f"Disk usage {usage.percent}% exceeds {MAX_USAGE_PERCENT}%, cleaning...")
    
    for days in RETENTION_STEPS:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        print(f"Deleting data older than {days} days ({cutoff.date()})...")
        
        for metric in METRICS:
            delete_old_data(camera_id, metric, cutoff)
        
        # Re-check after cleanup
        usage = psutil.disk_usage(DISK_PATH)
        if usage.percent <= MAX_USAGE_PERCENT:
            print(f"Cleanup successful. New usage: {usage.percent}%")
            return

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Disk space monitor for camera data')
    parser.add_argument('--camera-id', '-c', required=True, 
                       help='Camera ID to manage storage for')
    args = parser.parse_args()
    camera_id = args.camera_id.replace(':', '').upper()  # clean the id

    # Schedule with parameterized camera_id
    schedule.every(6).hours.do(lambda: check_disk_space(camera_id))
    
    print(f"Starting storage monitor for camera: {args.camera_id}")
    print(f"Retention steps: {RETENTION_STEPS} days")
    
    while True:
        schedule.run_pending()
        time.sleep(60)
    