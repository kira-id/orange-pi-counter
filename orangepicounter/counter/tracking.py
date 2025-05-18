import time

import numpy as np
from orangepicounter.config import Config
from orangepicounter.utils import CountManager

def calculate_object_matching_cost(track_history, detection, avg_v, avg_dsize):
    """
    Both track_history[*]['center'] and detection['center'] are (x_norm, y_norm) in [0,1].
    world_coords = (x_norm, y_norm).
    """
    last = track_history[-1]
    pred = last["center"] + avg_v

    # Directional check based on avg_v
    if not np.all(avg_v == 0) and len(track_history) > 1:  # Check if avg_v is non-zero
        displacement = detection["center"] - last["center"]
        dot_product = np.dot(displacement, avg_v)
        # print(detection["center"], (last["center"]), avg_v, dot_product)
        if dot_product < 0:
            # Apply a large penalty if detection is not in the viewing area
            return 1000

    # 1) velocity‐based prediction in normalized coords
    normed_pos_diff = np.linalg.norm(detection["center"] - pred)

    # ang_diff = calculate_angle_distance(mov_ang, detection["angle"])

    # 3) size normalization: world_coords store normalized w,h
    w_norm, h_norm = last["size"] * avg_dsize
    # if mov_ang < 45 or mov_ang > 135:
    #     norm_size = w_norm + Config.EPSILON
    # else:
    
    if len(track_history) > 1:
        norm_size = h_norm if abs(avg_v[1]) >= (avg_v[0]) else w_norm
    else:
        norm_size = h_norm

    # have to be multiplier to norm_size
    cost_pos = normed_pos_diff / (1.0 + norm_size)

    options = [last["area_ori"] * avg_dsize[0] * avg_dsize[1], detection["area_ori"]]
    index = np.argmax(options)
    # print(options[index], options[1 - index])
    area_diff = options[index] / options[1 - index]

    # Calculate total cost
    cost = cost_pos * area_diff

    return cost


def update_counts_track(tid, history, count_manager: CountManager,
        cached_is_suspicious: dict, cached_is_exit: dict, cached_is_entry: dict):
    if (
        # (tid not in matched_tids) or 
        cached_is_suspicious.get(tid, False)
    ):
        # print(f"Track {tid} is already marked as suspicious or insect.")
        return False

    # # detect insects
    # if len(history) >= Config.INSECT_HAPPENS_MIN_FRAMES:
    #     # calculate the standard deviation of the last frames
    #     is_insects = [True for obj in history if obj["std"] < Config.INSECT_MAX_STD]
    #     ratio = len(is_insects) / len(history)

    #     if ratio >= Config.INSECT_HAPPENS_RATIO:
    #         cached_is_insects[tid] = True
    #         print(f"Track {tid} is marked as insect. {ratio:.2f} ratio >= {Config.INSECT_HAPPENS_RATIO:.2f}")
    #         continue

    # normalized frame boundaries
    bottom_norm = 1.0

    # use the new ratio‐based thresholds directly
    bp_bottom = Config.BORDER_PROXIMITY_BOTTOM_RATIO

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
        # max_dist = np.linalg.norm(np.array([dx, dy]))

        if max_dist < (Config.SUSPICIOUS_SPEED_THRESHOLD_RATIO):
            cached_is_suspicious[tid] = True
            count_manager.mark_suspicious()
            print(f"Ignoring track {tid}: max axis range {max_dist:.2f} px < {Config.SUSPICIOUS_SPEED_THRESHOLD_RATIO}")
            return False

    if len(history) < Config.MIN_TRACK_LENGTH:
        return False

    # extremes in normalized y
    min_obj = min(history, key=lambda o: o["center"][1])
    max_obj = max(history, key=lambda o: o["center"][1])

    last = history[-1]

    # extreme flags
    is_down = last["center"][1] > min_obj["center"][1]
    is_up   = last["center"][1] < max_obj["center"][1]

    # normalized bbox bottoms/tops
    curr_bottom = last["center"][1] + last["size"][1] / 2.0
    # curr_center_x = last["center"][0]
    curr_top = last["center"][1] - last["size"][1] / 2.0

    # the world coords is the top x,y
    # min_bottom = min_obj["center"][1] + min_obj["size"][1] / 2.0
    min_top = min_obj["center"][1] - min_obj["size"][1] / 2.0
    max_bottom  = max_obj["center"][1] + max_obj["size"][1] / 2.0
    # max_top = max_obj["center"][1] - min_obj["size"][1] / 2.0
    max_center_x = max_obj["center"][0]

    bp_change = abs(min(1.0, max(0.0, max_center_x)) - 0.5) ** Config.BORDER_PROXIMITY_BOTTOM_FLAT_POWER
    bp_adapted = bottom_norm - bp_bottom - bp_change

    # EXIT (downward)
    if is_down and not (cached_is_exit.get(tid, None) is not None):
        delta_y = abs(last["center"][1] - min_obj["center"][1])
        if (bp_adapted <= curr_bottom and
            bp_adapted > min_top and
            delta_y >= Config.DIRECTION_THRESHOLD_RATIO_EXIT):
            count_manager.exits += 1
            count_manager.total_exits += 1
            cached_is_exit[tid] = (time.time(), True)
            return True
        # pass
    # ENTRY (upward)
    elif is_up and not (cached_is_entry.get(tid, None) is not None):
        delta_y = abs(last["center"][1] - max_obj["center"][1])
        # print((bp_adapted, curr_top ,
        #         bp_adapted, max_bottom ,
        #         delta_y, Config.DIRECTION_THRESHOLD_RATIO_ENTRY))
        if (bp_adapted >= curr_top and
            bp_adapted < max_bottom and
            delta_y >= Config.DIRECTION_THRESHOLD_RATIO_ENTRY):
            count_manager.entries += 1
            count_manager.total_entries += 1
            cached_is_entry[tid] = (time.time(), True)
            return False
        
    return False


"""
Only remove tracks that exit
"""
def update_counts(
        tracks: dict, count_manager: CountManager,
        cached_is_suspicious: dict, cached_is_exit: dict, cached_is_entry: dict,
):
    """
    tracks: {tid: [history_of_objs]}, each obj has 'center' and 'world_coords' normalized.
    count_manager.counted_tracks: set of tids already counted.
    """
    tracks_to_remove = []
    for tid, history in tracks.items():
        yes_remove = update_counts_track(tid, history, count_manager,
            cached_is_suspicious, cached_is_exit, cached_is_entry)
        if yes_remove: tracks_to_remove.append(tid)
    return tracks_to_remove
