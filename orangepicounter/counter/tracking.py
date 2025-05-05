# tracking.py
import numpy as np
from orangepicounter.config import Config
from orangepicounter.utils import CountManager, calculate_angle_distance, distance_to_virtual_line

def calculate_object_matching_cost(track_history, detection, avg_v, mov_ang):
    """
    Both track_history[*]['center'] and detection['center'] are (x_norm, y_norm) in [0,1].
    world_coords = (x_norm, y_norm).
    """
    last = track_history[-1]

    # 1) velocity‐based prediction in normalized coords
    if avg_v is None:
        avg_v = np.array([0.0, 0.0])
        # pos_diff = distance_to_virtual_line(
        #     detection["center"],
        #     last["line_start"],
        #     last["angle"]
        # )

    pred = last["center"] + avg_v
    pos_diff = np.linalg.norm(np.array(pred) - np.array(detection["center"]))

    ang_diff = calculate_angle_distance(mov_ang or 90.0, detection["angle"])

    # 3) size normalization: world_coords store normalized w,h
    w_norm, h_norm = last["size"]
    if mov_ang < 45 or mov_ang > 135:
        norm_size = w_norm + Config.EPSILON
    else:
        norm_size = h_norm + Config.EPSILON

    # have to be multiplier to norm_size
    # print(last["center"], np.array(detection["center"]), np.sqrt(np.sum((last["center"] - np.array(detection["center"])**2))), pos_diff, norm_size)
    cost_pos = pos_diff / norm_size

    options = [last["area"], detection["area"]]
    index = np.argmax(options)
    area_diff = np.sqrt(options[index] / options[1 - index])
    # print(detection["center"], pos_diff, norm_size, area_diff)
    # return cost_pos + 2 * ang_diff
    # print(ang_diff, area_diff)
    return cost_pos * area_diff + ang_diff


def size_metric(obj):
    w, h = obj["size"]
    return (w + h) / 2.0


"""
Only remove tracks that exit
"""
def update_counts(tracks: dict, count_manager: CountManager):
    """
    tracks: {tid: [history_of_objs]}, each obj has 'center' and 'world_coords' normalized.
    count_manager.counted_tracks: set of tids already counted.
    """
    tracks_to_remove = []

    # normalized frame boundaries
    bottom_norm = 1.0

    # use the new ratio‐based thresholds directly
    bp_bottom = Config.BORDER_PROXIMITY_BOTTOM_RATIO
    dir_thresh = Config.DIRECTION_THRESHOLD_RATIO

    diag_px = (Config.FRAME_SIZE[0]**2 + Config.FRAME_SIZE[1]**2)**0.5

    for tid, history in tracks.items():
        if len(history) >= Config.SUSPICIOUS_SPEED_EVAL_FRAMES:
            recent_history = history[-Config.SUSPICIOUS_SPEED_EVAL_FRAMES:]
            
            # Initialize with first point's coordinates
            min_x = max_x = recent_history[0]["center"][0]
            min_y = max_y = recent_history[0]["center"][1]
            
            # Find extreme coordinates in O(n) time
            for point in recent_history:
                x, y = point["center"]
                min_x = min(min_x, x)
                max_x = max(max_x, x)
                min_y = min(min_y, y)
                max_y = max(max_y, y)
            
            # Calculate axis-aligned maximum distances
            dx = max_x - min_x
            dy = max_y - min_y
            max_dist = np.hypot(dx, dy)

            if max_dist < (Config.SUSPICIOUS_SPEED_THRESHOLD_RATIO * diag_px):
                count_manager.mark_suspicious()
                print(f"Ignoring track {tid}: max axis range {max_dist:.2f} px < {Config.SUSPICIOUS_SPEED_THRESHOLD_RATIO * diag_px}")
                continue

        if tid in count_manager.counted_tracks or len(history) < Config.MIN_TRACK_LENGTH:
            continue

        # extremes in normalized y
        min_obj = min(history, key=lambda o: o["center"][1])
        max_obj = max(history, key=lambda o: o["center"][1])
        delta_y = max_obj["center"][1] - min_obj["center"][1]

        last = history[-1]

        # extreme flags
        is_down = abs(last["center"][1] - max_obj["center"][1]) < Config.EXTREME_TOL
        is_up   = abs(last["center"][1] - min_obj["center"][1]) < Config.EXTREME_TOL

        # normalized bbox bottoms/tops
        y, h = last["world_coords"][1], last["size"][1]
        curr_bottom = y + h

        # the world coords is the top x,y
        min_bottom = min_obj["world_coords"][1] + min_obj["size"][1]
        max_bottom  = max_obj["world_coords"][1] + max_obj["size"][1]

        # EXIT (downward)
        if is_down:
            if (bottom_norm - curr_bottom <= bp_bottom and
                bottom_norm - min_bottom > bp_bottom and
                delta_y > dir_thresh):
                # print(max_obj, min_obj, bottom_norm - curr_bottom, bottom_norm - min_bottom)
                # print(tid)
                count_manager.exits += 1
                count_manager.total_exits += 1
                count_manager.counted_tracks.add(tid)
                tracks_to_remove.append(tid)
                continue

        # ENTRY (upward)
        elif is_up:
            if (bottom_norm - curr_bottom > bp_bottom and
                bottom_norm - max_bottom <= bp_bottom and
                delta_y > dir_thresh):
                count_manager.entries += 1
                count_manager.total_entries += 1
                count_manager.counted_tracks.add(tid)
                # tracks_to_remove.append(tid)
                continue

    return tracks_to_remove
