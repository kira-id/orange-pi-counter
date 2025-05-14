#!/usr/bin/env python3
import argparse
import copy
from datetime import timezone, datetime
import json
from math import atan2, degrees
from pathlib import Path
import time
from uuid import uuid4

import cv2

import numpy as np
from orangepicounter.config import Config
from orangepicounter.database.local_db import (
    get_pause,
    get_shouldvisualize,
    get_visualize_file,
    init_tables,
    insert_count,
    set_debugframe,
    set_heartbeat_camera,
    set_movement,
    set_suspicious,
)
from orangepicounter.helpers.image import serialize_opencv
from orangepicounter.utils import CountManager, MetricType
from orangepicounter.counter.processing import process_video_frame
from orangepicounter.counter.tracking import update_counts, calculate_object_matching_cost
from orangepicounter.counter.visualization import draw_detections, draw_tracks, display_frame


def parse_args():
    parser = argparse.ArgumentParser(
        description="Run orangepicounter on a video file or stream URL"
    )

    # Positional: filename or stream URL
    parser.add_argument(
        "filename",
        help="Path to video file (e.g. ./video.mp4) or stream URL (rtsp://…)"
    )

    parser.add_argument(
        "camera_id",
        help="Unique identifier for the camera (required)"
    )

    # Helper to parse booleans from strings
    def str2bool(v):
        if isinstance(v, bool):
            return v
        val = v.lower()
        if val in ("yes", "true", "t", "y", "1"):
            return True
        if val in ("no", "false", "f", "n", "0"):
            return False
        raise argparse.ArgumentTypeError("Boolean value expected")

    # Dynamically add one CLI flag per uppercase Config attribute
    for name, default in vars(Config).items():
        if not name.isupper():
            continue
        arg = f"--{name.lower()}"
        help_txt = f"{name} (default: {default})"
        if isinstance(default, bool):
            parser.add_argument(arg, type=str2bool, nargs="?", const=True,
                                default=default, help=help_txt)
        elif isinstance(default, int):
            parser.add_argument(arg, type=int, default=default, help=help_txt)
        elif isinstance(default, float):
            parser.add_argument(arg, type=float, default=default, help=help_txt)
        elif isinstance(default, str):
            parser.add_argument(arg, type=str, default=default, help=help_txt)
        elif isinstance(default, (list, tuple)):
            elem_type = type(default[0]) if default else str
            parser.add_argument(arg, type=elem_type, nargs=len(default),
                                default=default, help=help_txt)
        elif isinstance(default, dict):
            parser.add_argument(arg, type=json.loads, default=default,
                                help=help_txt + " (JSON format)")
        # else: skip unsupported types

    return parser.parse_args()

def generate_visualization(processed_frame, current_objs, tracks, count_manager: CountManager):
    vis = cv2.cvtColor(processed_frame, cv2.COLOR_GRAY2BGR)
    
    # Create the border line
    border = 1.0 - Config.BORDER_PROXIMITY_BOTTOM_RATIO
    for i in np.linspace(0, 0.5, 5):
        x = i
        y = border - i ** Config.BORDER_PROXIMITY_BOTTOM_FLAT_POWER
        # cv2.line(vis, (x, 0), (x, vis.shape[0]), (255, 0, 0), 2)
        cv2.circle(
            vis,
            (int((0.5 + x) * vis.shape[1]), int(y * vis.shape[0])),
            1, (255,255,255), -1)
        cv2.circle(
            vis,
            (int((0.5 - x) * vis.shape[1]), int(y * vis.shape[0])),
            1, (255,255,255), -1)

    draw_detections(vis, current_objs)
    draw_tracks(vis, tracks)

    # cv2.line(vis, (0, 0), (511,511), (255,0,0), 2)

    # 1) after drawing your detections and tracks, but before display_frame:
    # get current timezone.utc time as string
    # timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S utc")
    timestamp = datetime.now(timezone.utc).strftime("%m-%d %H:%M:%S utc")

    # 2) now continue with your display and debug-frame logic:
    # print(count_manager.total_entries)
    vis = display_frame(vis, count_manager.total_entries, count_manager.total_exits, timestamp)
    
    return vis

def run(cap, camera_id, localdebug=False):
    """
    Main processing loop. Reads from `filename` (file or stream),
    does background subtraction, tracking, counting, and optional visualization.
    """
    bg_sub = cv2.createBackgroundSubtractorMOG2(
        history=Config.BACKGROUND_HISTORY,
        varThreshold=Config.BACKGROUND_VAR_THRESHOLD,
        detectShadows=Config.BACKGROUND_DETECT_SHADOWS
    )
    # bg_sub = cv2.createBackgroundSubtractorKNN(
    #     history=Config.BACKGROUND_HISTORY,
    #     dist2Threshold=Config.BACKGROUND_VAR_THRESHOLD,
    #     detectShadows=Config.BACKGROUND_DETECT_SHADOWS,
    # )

    tracks = {}
    countdowns = {}
    avg_vs = {}
    cached_is_suspicious = {}
    cached_is_exit = {}
    cached_is_entry = {}

    def local_variable_cleanup(tid):
        # print(cached_is_entry[tid], cached_is_exit[tid])

        tracks.pop(tid, None)
        countdowns.pop(tid, None)
        avg_vs.pop(tid, None)
        cached_is_suspicious.pop(tid, None)
        cached_is_entry.pop(tid, None)
        cached_is_exit.pop(tid, None)

    def local_variable_add(tid, obj, avg_v=None, cached_exit=False, cached_entry=False):
        tracks[tid] = [obj]
        countdowns[tid] = Config.MAX_COUNTDOWN

        if avg_v is not None:
            avg_vs[tid] = avg_v
        cached_is_suspicious[tid] = False
        cached_is_entry[tid] = cached_entry
        cached_is_exit[tid] = cached_exit

    # prepare the data handling
    set_movement(camera_id, False)
    set_suspicious(camera_id, False)
    count_manager = CountManager()

    frame_counter = 0
    time_passed = time.time()
    status = 0

    file_out = None

    init_tables(camera_id)

    while cap.isOpened():
        # start_time = time.time()
        ret, frame = cap.read()

        if not ret:
            break

        frame_counter = (frame_counter + 1) % Config.FRAME_COUNTER_MAX

        processed_frame, current_objs, movement_ratio = process_video_frame(
            frame, bg_sub, frame_counter
        )

        # skip initial frames & camera‑move frames
        if frame_counter < Config.INITIAL_SKIP_FRAMES:
            continue
        if movement_ratio > Config.MOVEMENT_RATIO_THRESHOLD:
            count_manager.mark_camera_movement()
            print(f"[Frame {frame_counter}] camera moving (ratio={movement_ratio:.3f})")
            continue

        # --- tracking logic ---
        # print(tracks.keys())

        track_ids = list(tracks.keys())

        # generate predictions
        for track_idx, tid in enumerate(track_ids):
            track_history = tracks[tid]
            last = track_history[-1]
            # print(f"track {tid} history: {track_history}")
            if len(track_history) >= 2:
                # total_w = 0
                # N = len(track_history)
                # last_velocity = None
                # accelerations = []

                # for i in range(1, N):
                #     prev = track_history[i-1]["center"]
                #     curr = track_history[i]["center"]
                #     curr_velocity = (curr[0]-prev[0], curr[1]-prev[1])
                    
                #     if last_velocity is not None:
                #         dt = 1
                #         accelerations.append(
                #             ((curr_velocity[0]-last_velocity[0]) * dt,
                #             (curr_velocity[1]-last_velocity[1]) * dt)
                #         )
                #         # print(f"acceleration: {accelerations[-1]}")
                #         total_w += dt

                #     # print(curr_velocity, last_velocity, curr, prev)

                #     last_velocity = curr_velocity

                # if len(accelerations) == 0:
                #     avg_accel = (0.0, 0.0)
                # else:
                #     avg_accel = (
                #         sum(v[0] for v in accelerations)/total_w,
                #         sum(v[1] for v in accelerations)/total_w
                #     )
                
                # # depend on the position in frame
                # # avg_v = np.array(avg_v)
                # # avg_v = avg_v * (1.0 + 0.2 * track_history[-1]["center"][1])
                # # print((1.0 + 0.2 * track_history[-1]["center"][1]))

                # avg_vs[tid] = (
                #     last_velocity[0] + avg_accel[0],
                #     last_velocity[1] + avg_accel[1],
                # )

                # velocities = [
                #     track_history[i]["center"] - track_history[i-1]["center"]
                #     for i in range(1, len(track_history))]
                # avg_v = np.average(velocities, axis=0)

                prev = track_history[-2]["center"]
                curr = track_history[-1]["center"]
                avg_v = curr - prev
                # print(f"track {tid} history: {track_history}")
                # print("tid", tid, "avg_v", avg_v, prev, curr)
                # avg_v = velocities[-1]
                # print(avg_v)
                # 2) movement angle
                # mv = last["center"] - track_history[-2]["center"]
                # print(f"track {tid} history: {track_history[-2]['center']} -> {last['center']}")
                # mov_ang = (degrees(atan2(mv[1], mv[0])) % 360)
                # print(f"track {tid} angle: {mov_ang}")
                # print(tid, mov_ang)
            else:
                # mov_ang = last["angle"] % 180
                # print(tid, mov_ang)

                avg_v = avg_vs.get(tid, None)
                if avg_v is None:
                    distance_to_center = np.array((0.5, 0.5)) - last["center"]
                    avg_v = distance_to_center * Config.INITIAL_VELOCITY_FACTOR
            
            # print("tracks", tracks[tid])
            avg_vs[tid] = avg_v

        if tracks and current_objs:
            valid_matches = []

            # print()
            for obj_idx, obj in enumerate(current_objs):
                for track_idx, tid in enumerate(track_ids):
                    cost = calculate_object_matching_cost(
                        tracks[tid],
                        obj,
                        avg_vs[tid],
                    )
                    # print("-", tid, obj_idx, cost)
                    if cost <= Config.MAX_TRACK_COST:
                        valid_matches.append((obj_idx, track_idx, cost))
            valid_matches.sort(key=lambda x: x[2])

            matched_objs = set()
            matched_tracks = set()

            for obj_idx, track_idx, cost in valid_matches:
                if obj_idx not in matched_objs and track_idx not in matched_tracks:
                    tid = track_ids[track_idx]
                    tracks[tid].append(current_objs[obj_idx])
                    countdowns[tid] = Config.MAX_COUNTDOWN
                    matched_objs.add(obj_idx)
                    matched_tracks.add(track_idx)

            # new detections → new tracks
            for obj_idx, obj in enumerate(current_objs):
                if obj_idx not in matched_objs:
                    tid = str(uuid4())
                    local_variable_add(tid, obj)

            # decrement countdown for lost tracks
            for track_idx, tid in enumerate(track_ids):
                if track_idx not in matched_tracks:
                    countdowns[tid] -= 1
                    if countdowns[tid] <= 0:
                        local_variable_cleanup(tid)
                    else:
                        avg_v = avg_vs[tid]
                        if avg_v is not None:
                            last = copy.deepcopy(tracks[tid][-1])
                            # print(f"track {tid} history: {last['center']}")
                            last["center"] += avg_v
                            # print(tracks[tid][-1]["center"], last["center"])
                            tracks[tid].append(last)

        elif current_objs:
            # no existing tracks → initialize
            for obj in current_objs:
                tid = str(uuid4())
                local_variable_add(tid, obj)
        else:
            # no detections → decrement all
            for tid in list(tracks.keys()):
                countdowns[tid] -= 1
                if countdowns[tid] <= 0:
                    local_variable_cleanup(tid)
                else:
                    avg_v = avg_vs[tid]
                    if avg_v is not None:
                        last = copy.deepcopy(tracks[tid][-1])
                        last["center"] += avg_v
                        tracks[tid].append(last)

        # counting & cleanup
        # update_counts(tracks, count_manager)
        update_counts(
            tracks,
            count_manager,
            cached_is_suspicious=cached_is_suspicious,
            cached_is_entry=cached_is_entry,
            cached_is_exit=cached_is_exit,
        )
        # for tid in tracks_to_remove:
        #     obj = tracks[tid][-1]
        #     avg_v = avg_vs[tid]
        #     cached_exit = cached_is_exit.get(tid, False)
        #     cached_entry = cached_is_entry.get(tid, False)
        #     local_variable_cleanup(tid)
        #     local_variable_add(tid, obj, avg_v, cached_exit, cached_entry)
        # for tid in tracks_history_to_reset:
        #     obj = tracks[tid][-1]
        #     avg_v = avg_vs[tid]
        #     cached_exit = cached_is_exit.get(tid, False)
        #     cached_entry = cached_is_entry.get(tid, False)
        #     local_variable_cleanup(tid)
        #     local_variable_add(tid, obj, avg_v, cached_exit, cached_entry)

        # filter tracks if outside of frame (when more than one track)
        for tid, history in list(tracks.items()):
            if len(history) > 1:
                coords = history[-1]["center"]
                size = history[-1]["size"]
                w = size[0]
                h = size[1]
                x = coords[0] - w / 2.0
                y = coords[1] - h / 2.0

                # Skip if completely outside frame (no clipping)
                if x + w < 0 or y + h < 0 or x > 1.0 or y > 1.0:
                    local_variable_cleanup(tid)

        # store to database
        if (
            count_manager.moving or
            count_manager.suspicious or
            (time.time() - time_passed)
            >= Config.SYNC_LOCAL_DATABASE_INTERVAL
        ):
            time_passed = time.time()

            status = store_db_periodically(count_manager=count_manager, camera_id=camera_id)
            
            # also check for pause
            paused = get_pause(camera_id)
            if paused:
                print("Camera is paused")
            status = 1 if paused else status

            if status == 0:
                set_heartbeat_camera(camera_id)
            else:
                break

        if get_visualize_file(camera_id):
            if file_out is None:
                print(f"Recording video for {camera_id}")
                recordings_dir = Path(Config.ROOT_DIRECTORY) / "recordings"
                recordings_dir.mkdir(parents=True, exist_ok=True)

                fourcc = cv2.VideoWriter_fourcc(*"MJPG")
                filename = f"{camera_id}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}.avi"
                file_path = recordings_dir / filename

                print(f"--- Will be stored to {file_path}")

                file_out = cv2.VideoWriter(
                    str(file_path),  # Convert Path to string for VideoWriter
                    fourcc,
                    15.0,
                    Config.FRAME_SIZE,
                )

                if not file_out.isOpened():
                    raise RuntimeError(f"Failed to open video writer for {camera_id}")
            
            vis = generate_visualization(processed_frame, current_objs, tracks, count_manager)
            file_out.write(vis)
        else:
            if file_out is not None:
                print(f"Stopping video recording for {camera_id}")
                file_out.release()
                file_out = None

        # optional viz
        if localdebug:
            # 1) generate visualization
            vis = generate_visualization(processed_frame, current_objs, tracks, count_manager)
            vis = cv2.resize(vis, (640, 360))  
            cv2.imshow("vis", vis)
            key = cv2.waitKey(0) & 0xFF
            if key == ord('q'):
                break

        if get_shouldvisualize(camera_id):
            # 1) generate visualization
            vis = generate_visualization(processed_frame, current_objs, tracks, count_manager)
            
            set_debugframe(camera_id, datetime.now(timezone.utc), serialize_opencv(vis))

    store_db_periodically(count_manager=count_manager, camera_id=camera_id)

    print("out of counting loop. total counts:")
    print(f"- entries: {count_manager.entries}, total: {count_manager.total_entries}")
    print(f"- exits: {count_manager.exits}, total: {count_manager.total_exits}")

    if file_out is not None:
        print(f"Stopping video recording for {camera_id}")
        file_out.release()
        file_out = None

    return {
        "entries": count_manager.total_entries,
        "exits": count_manager.total_exits,
        "moving": status == 1,
    }


"""
Status has to be 0, otherwise it is moving or suspicious

The situation in which it happens is when the camera is moving
"""
def store_db_periodically(count_manager: CountManager, camera_id: str):
    status = 0

    if count_manager.entries > 0:
        insert_count(
            camera_id,
            MetricType.ENTRY,
            datetime.now(timezone.utc),
            count_manager.entries
        )
        count_manager.entries = 0

    if count_manager.exits > 0:
        insert_count(
            camera_id,
            MetricType.EXIT,
            datetime.now(timezone.utc),
            count_manager.exits
        )
        count_manager.exits = 0

    if count_manager.moving:
        set_movement(camera_id, False)
        status = 1

    if count_manager.suspicious:
        set_suspicious(camera_id, True)
        count_manager.suspicious = False

    return status


if __name__ == "__main__":
    args = parse_args()

    # Patch Config class with any CLI overrides
    for name, default in vars(Config).items():
        if name.isupper() and hasattr(args, name.lower()):
            setattr(Config, name, getattr(args, name.lower()))

    # And finally, run
    cap = cv2.VideoCapture(args.filename)
    run(cap, args.camera_id, localdebug=True)
    cap.release()
    cv2.destroyAllWindows()
