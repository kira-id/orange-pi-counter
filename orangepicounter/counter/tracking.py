from math import atan2, degrees
import numpy as np
from orangepicounter.config import Config
from orangepicounter.utils import calculate_angle_distance, distance_to_virtual_line

def calculate_object_matching_cost(track_history, detection):
    epsilon = 1e-6  # Prevent division by zero
    last_track = track_history[-1]

    # Compute robust velocity and predicted position
    if len(track_history) >= 2:
        velocities = []
        weights = []
        for i in range(1, len(track_history)):
            prev = track_history[i - 1]["center"]
            current = track_history[i]["center"]
            dt = len(track_history) - i
            velocities.append(((current[0] - prev[0]) * dt, (current[1] - prev[1]) * dt))
            weights.append(dt)

        total_weight = sum(weights)
        avg_velocity = (
            sum(v[0] for v in velocities) / (total_weight + epsilon),
            sum(v[1] for v in velocities) / (total_weight + epsilon)
        )
        predicted_position = (
            last_track["center"][0] + avg_velocity[0],
            last_track["center"][1] + avg_velocity[1]
        )
        position_diff = np.linalg.norm(np.array(predicted_position) - np.array(detection["center"]))
    else:
        predicted_position = last_track["center"]
        position_diff = distance_to_virtual_line(
            detection["center"],
            last_track["center"],
            last_track["angle"]
        )

    # Determine overall movement angle
    if len(track_history) >= 2:
        movement_vector = np.array(last_track["center"]) - np.array(track_history[0]["center"])
        movement_angle = degrees(atan2(movement_vector[1], movement_vector[0])) % 180
    else:
        movement_angle = last_track["angle"]

    angle_diff = calculate_angle_distance(movement_angle, detection["angle"])

    # Frame and border sizing
    border_x = int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[0])
    border_y = int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[1])
    full_width = Config.FRAME_SIZE[0] + 2 * border_x
    full_height = Config.FRAME_SIZE[1] + 2 * border_y

    # Bounding box normalization
    _, _, bbox_w, bbox_h = last_track["world_coords"]

    if movement_angle < 45 or movement_angle > 135:
        norm_size = bbox_w / (full_width + epsilon)
    else:
        norm_size = bbox_h / (full_height + epsilon)

    cost_pos = position_diff / (norm_size + epsilon)
    cost = cost_pos + angle_diff * 2
    return cost

def update_counts(tracks, border_size, count_manager):
    tracks_to_remove = []
    border_x, border_y = border_size
    original_top = border_y
    original_bottom = border_y + Config.FRAME_SIZE[1]

    def size_metric(obj):
        _, _, w, h = obj["world_coords"]
        return (w + h) / 2.0

    for track_id, history in tracks.items():
        if track_id in count_manager.counted_tracks or len(history) < Config.MIN_TRACK_LENGTH:
            continue

        min_obj = min(history, key=lambda obj: obj["center"][1])
        max_obj = max(history, key=lambda obj: obj["center"][1])
        delta_y = (max_obj["center"][1] - min_obj["center"][1]) * (Config.FRAME_SIZE[1] + 2 * border_y)

        sizes = [size_metric(obj) for obj in history]
        median_size = np.median(sizes)
        last_obj = history[-1]
        first_obj = history[0]
        last_size = size_metric(last_obj)
        first_size = size_metric(first_obj)

        is_extreme_down = abs(last_obj["center"][1] - max_obj["center"][1]) < Config.EXTREME_TOL
        is_extreme_up = abs(last_obj["center"][1] - min_obj["center"][1]) < Config.EXTREME_TOL

        x, y, w, h = last_obj["world_coords"]
        x_min, y_min, w_min, h_min = min_obj["world_coords"]
        x_max, y_max, w_max, h_max = max_obj["world_coords"]

        current_top = y
        current_bottom = y + h
        min_top = y_min
        min_bottom = y_min + h_min
        max_top = y_max
        max_bottom = y_max + h_max

        # Exit (down)
        if is_extreme_down:
            if (original_bottom - current_bottom < Config.BORDER_PROXIMITY_BOTTOM and
                min_top - original_top < Config.BORDER_PROXIMITY_TOP and
                delta_y > Config.DIRECTION_THRESHOLD):
                if last_size >= first_size * (1 - Config.SIZE_TOL) and last_size >= median_size * (1 - Config.SIZE_TOL):
                    count_manager.exits += 1
                    count_manager.counted_tracks.add(track_id)
                    tracks_to_remove.append(track_id)
                    continue

        # Entry (up)
        elif is_extreme_up:
            if (current_top - original_top < Config.BORDER_PROXIMITY_TOP and
                original_bottom - max_bottom < Config.BORDER_PROXIMITY_BOTTOM and
                delta_y > Config.DIRECTION_THRESHOLD):
                if last_size <= first_size * (1 + Config.SIZE_TOL) and last_size <= median_size * (1 + Config.SIZE_TOL):
                    count_manager.entries += 1
                    count_manager.counted_tracks.add(track_id)
                    tracks_to_remove.append(track_id)
                    continue

    return tracks_to_remove
