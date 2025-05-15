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
        self.entries = 0
        self.exits = 0

        self.total_entries = 0
        self.total_exits = 0

        # New fields for tracking flags and their timestamps
        self.suspicious = False
        self.moving = False

        self.last_suspicious_time = datetime.now()  # Unix timestamp
        self.last_camera_movement_time = datetime.now()  # Unix timestamp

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
    # Calculate the absolute difference between the two angles
    diff = abs(angle1 - angle2)
    # Find the minimal angular difference (considering the circular nature of angles)
    min_diff = min(diff, 360 - diff)
    # Return the result normalized by 90 degrees
    return min_diff / 90.0

def cosine_similarity(vec1, vec2):
    """
    Calculate the cosine similarity between two vectors.
    :param vec1: First vector
    :param vec2: Second vector
    :return: Cosine similarity value
    """
    dot_product = np.dot(vec1, vec2)
    norm_a = np.linalg.norm(vec1)
    norm_b = np.linalg.norm(vec2)
    
    if norm_a == 0 or norm_b == 0:
        return 0.0
    
    return (dot_product / (norm_a * norm_b) + 1) / 2.0

def distance_to_virtual_line(point, origin, angle):
    angle_rad = radians(angle)
    return abs(
        (point[0] - origin[0]) * np.sin(angle_rad) -
        (point[1] - origin[1]) * np.cos(angle_rad)
    )

def get_root_directory():
    Path(Config.ROOT_DIRECTORY).mkdir(parents=True, exist_ok=True)
    return Config.ROOT_DIRECTORY
