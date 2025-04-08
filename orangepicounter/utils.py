import numpy as np
from math import radians

class CountManager:
    def __init__(self):
        self.entries = 0
        self.exits = 0
        self.counted_tracks = set()

def calculate_angle_distance(angle1, angle2):
    return (abs(angle1 - angle2) % 90) / 90

def distance_to_virtual_line(point, origin, angle):
    angle_rad = radians(angle)
    return abs(
        (point[0] - origin[0]) * np.sin(angle_rad) -
        (point[1] - origin[1]) * np.cos(angle_rad)
    )
