# tracking.py
from math import atan2, degrees
import numpy as np
from orangepicounter.config import Config
from orangepicounter.utils import calculate_angle_distance, distance_to_virtual_line

def calculate_object_matching_cost(track_history, detection):
    """
    Both track_history[*]['center'] and detection['center'] are (x_norm, y_norm) in [0,1].
    world_coords = (x_norm, y_norm).
    """
    epsilon = 1e-6
    last = track_history[-1]

    # 1) velocity‐based prediction in normalized coords
    if len(track_history) >= 2:
        velocities = []
        weights = []
        N = len(track_history)
        for i in range(1, N):
            prev = track_history[i-1]["center"]
            curr = track_history[i]["center"]
            dt = N - i
            velocities.append(((curr[0]-prev[0])*dt, (curr[1]-prev[1])*dt))
            weights.append(dt)
        total_w = sum(weights)
        avg_v = (sum(v[0] for v in velocities)/(total_w+epsilon),
                 sum(v[1] for v in velocities)/(total_w+epsilon))
        pred = (last["center"][0] + avg_v[0],
                last["center"][1] + avg_v[1])
        pos_diff = np.linalg.norm(np.array(pred) - np.array(detection["center"]))
    else:
        pos_diff = distance_to_virtual_line(
            detection["center"],
            last["line_start"],
            last["angle"]
        )

    # 2) movement angle
    if len(track_history) >= 2:
        mv = np.array(last["center"]) - np.array(track_history[-2]["center"])
        mov_ang = degrees(atan2(mv[1], mv[0])) % 180
    else:
        mov_ang = last["angle"] % 180

    ang_diff = calculate_angle_distance(mov_ang, detection["angle"])

    # 3) size normalization: world_coords store normalized w,h
    w_norm, h_norm = last["size"]
    if mov_ang < 45 or mov_ang > 135:
        norm_size = w_norm + epsilon
    else:
        norm_size = h_norm + epsilon
    cost_pos = pos_diff / norm_size

    return cost_pos + ang_diff * 2


def size_metric(obj):
    w, h = obj["size"]
    return (w + h) / 2.0


def update_counts(tracks, count_manager):
    """
    tracks: {tid: [history_of_objs]}, each obj has 'center' and 'world_coords' normalized.
    count_manager.counted_tracks: set of tids already counted.
    """
    tracks_to_remove = []

    # normalized frame boundaries
    top_norm = 0.0
    bottom_norm = 1.0

    # use the new ratio‐based thresholds directly
    bp_bottom = Config.BORDER_PROXIMITY_BOTTOM_RATIO
    bp_top    = Config.BORDER_PROXIMITY_TOP_RATIO
    dir_thresh= Config.DIRECTION_THRESHOLD_RATIO

    diag_px = (Config.FRAME_SIZE[0]**2 + Config.FRAME_SIZE[1]**2)**0.5

    for tid, history in tracks.items():
        if len(history) >= Config.SUSPICIOUS_SPEED_EVAL_FRAMES:
            total_dist = 0.0
            for i in range(-Config.SUSPICIOUS_SPEED_EVAL_FRAMES, -1):
                dx = history[i + 1]["center"][0] - history[i]["center"][0]
                dy = history[i + 1]["center"][1] - history[i]["center"][1]
                total_dist += np.hypot(dx, dy)

            avg_dist_per_frame = total_dist / (Config.SUSPICIOUS_SPEED_EVAL_FRAMES - 1)
            speed_px_per_frame = avg_dist_per_frame * diag_px

            if speed_px_per_frame < (Config.SUSPICIOUS_SPEED_THRESHOLD_RATIO * diag_px):
                count_manager.mark_suspicious()
                print(f"Ignoring track {tid}: avg speed {speed_px_per_frame:.2f} px/frame < {Config.SUSPICIOUS_SPEED_THRESHOLD_RATIO * diag_px}")
                continue

        if tid in count_manager.counted_tracks or len(history) < Config.MIN_TRACK_LENGTH:
            continue

        # extremes in normalized y
        min_obj = min(history, key=lambda o: o["center"][1])
        max_obj = max(history, key=lambda o: o["center"][1])
        delta_y = max_obj["center"][1] - min_obj["center"][1]

        # sizes
        sizes = [size_metric(o) for o in history]
        last = history[-1]
        first= history[0]
        last_sz = size_metric(last)
        min_obj_sz = size_metric(min_obj)
        max_obj_sz= size_metric(max_obj)

        # extreme flags
        is_down = abs(last["center"][1] - max_obj["center"][1]) < Config.EXTREME_TOL
        is_up   = abs(last["center"][1] - min_obj["center"][1]) < Config.EXTREME_TOL

        # normalized bbox bottoms/tops
        y, h = last["world_coords"][1], last["size"][1]
        curr_top    = y
        curr_bottom = y + h
        min_top     = min_obj["world_coords"][1]
        max_bottom  = max_obj["world_coords"][1] + max_obj["size"][1]

        # EXIT (downward)
        if is_down:
            if (bottom_norm - curr_bottom < bp_bottom and
                min_top - top_norm     < bp_top and
                delta_y > dir_thresh):
                if last_sz >= min_obj_sz*(1-Config.SIZE_TOL):
                    count_manager.exits += 1
                    count_manager.counted_tracks.add(tid)
                    tracks_to_remove.append(tid)
                    continue

        # ENTRY (upward)
        elif is_up:
            if (curr_top - top_norm     < bp_top and
                bottom_norm - max_bottom < bp_bottom and
                delta_y > dir_thresh):
                if last_sz <= max_obj_sz*(1+Config.SIZE_TOL):
                    count_manager.entries += 1
                    count_manager.counted_tracks.add(tid)
                    tracks_to_remove.append(tid)
                    continue

    return tracks_to_remove
