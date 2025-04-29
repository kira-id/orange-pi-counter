from datetime import datetime
from enum import Enum
import numpy as np
from math import radians
import time

from pathlib import Path

from orangepicounter.config import Config


class MetricType(Enum):
    ENTRY = "entry"
    EXIT = "exit"
    # MOVING = "moving"
    # SUSPICIOUS = "suspicious"
    # RESET = "reset"
    
class CountManager:
    def __init__(self):
        self._entries = 0
        self._exits = 0

        self._total_entries = 0
        self._total_exits = 0

        self.counted_tracks = set()

        # New fields for tracking flags and their timestamps
        self.suspicious = False
        self.moving = False

        self.last_suspicious_time = datetime.now()  # Unix timestamp
        self.last_camera_movement_time = datetime.now()  # Unix timestamp

    @property
    def entries(self):
        return self._entries
    
    @entries.setter
    def entries(self, value):
        self._entries = value
        self._total_entries += value

    @property
    def exits(self):
        return self._exits
    
    @exits.setter
    def exits(self, value):
        self._exits = value
        self._total_exits += value
    
    @property
    def total_entries(self):
        return self._total_entries

    @property
    def total_exits(self):
        return self._total_exits

    def reset_entries(self):
        self._entries = 0

    def reset_exits(self):
        self._exits = 0

    def mark_suspicious(self):
        self.suspicious = True
        self.last_suspicious_time = datetime.now()

    def mark_camera_movement(self):
        self.moving = True
        self.last_camera_movement_time = datetime.now()

    def reset_flags(self):
        self.suspicious = False
        self.moving = False

def calculate_angle_distance(angle1, angle2):
    return (abs(angle1 - angle2) % 90) / 90

def distance_to_virtual_line(point, origin, angle):
    angle_rad = radians(angle)
    return abs(
        (point[0] - origin[0]) * np.sin(angle_rad) -
        (point[1] - origin[1]) * np.cos(angle_rad)
    )

def get_root_directory():
    Path(Config.ROOT_DIRECTORY).mkdir(parents=True, exist_ok=True)
    return Config.ROOT_DIRECTORY
