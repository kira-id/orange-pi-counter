#!/usr/bin/env python3
import argparse
from datetime import datetime
import json
import cv2
import time
from uuid import uuid4

from orangepicounter.config import Config
from orangepicounter.database.mysql_db import init_tables, insert_count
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


def run(cap, camera_id):
    """
    Main processing loop. Reads from `filename` (file or stream),
    does background subtraction, tracking, counting, and optional visualization.
    """
    bg_sub = cv2.createBackgroundSubtractorMOG2(
        history=Config.BACKGROUND_HISTORY,
        varThreshold=Config.BACKGROUND_VAR_THRESHOLD,
        detectShadows=Config.BACKGROUND_DETECT_SHADOWS
    )

    tracks = {}
    countdowns = {}
    count_manager = CountManager()
    frame_counter = 0
    time_passed = time.time()

    run_passed_time = time.time()
    start_loop = True

    init_tables(camera_id)

    while cap.isOpened():
        # when there is movement or suspicious thing, it will freeze for MOVING_DELAY time
        if start_loop:
            start_time = time.time()
            ret, frame = cap.read()
            if not ret:
                break

            frame_counter += 1

            _, current_objs, movement_ratio = process_video_frame(
                frame, bg_sub, frame_counter
            )

            # skip initial frames & camera‑move frames
            if frame_counter < Config.INITIAL_SKIP_FRAMES:
                continue
            if movement_ratio > Config.MOVEMENT_RATIO_THRESHOLD:
                count_manager.mark_camera_movement()
                print(f"[Frame {frame_counter}] camera moving (ratio={movement_ratio:.3f})")
                continue

            # --- tracking logic (unchanged) ---
            if tracks and current_objs:
                valid_matches = []
                track_ids = list(tracks.keys())
                for obj_idx, obj in enumerate(current_objs):
                    for track_idx, tid in enumerate(track_ids):
                        cost = calculate_object_matching_cost(tracks[tid], obj)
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
                        tracks[tid] = [obj]
                        countdowns[tid] = Config.MAX_COUNTDOWN

                # decrement countdown for lost tracks
                for track_idx, tid in enumerate(track_ids):
                    if track_idx not in matched_tracks:
                        countdowns[tid] -= 1
                        if countdowns[tid] <= 0:
                            del tracks[tid]
                            del countdowns[tid]

            elif current_objs:
                # no existing tracks → initialize
                for obj in current_objs:
                    tid = str(uuid4())
                    tracks[tid] = [obj]
                    countdowns[tid] = Config.MAX_COUNTDOWN

            else:
                # no detections → decrement all
                for tid in list(tracks.keys()):
                    countdowns[tid] -= 1
                    if countdowns[tid] <= 0:
                        del tracks[tid]
                        del countdowns[tid]

            # counting & cleanup
            tracks_to_remove = update_counts(tracks, count_manager)
            for tid in tracks_to_remove:
                tracks.pop(tid, None)
                countdowns.pop(tid, None)

            start_loop = True
            # store to database
            if (
                (time.time() - time_passed)
                >= Config.SYNC_LOCAL_DATABASE_INTERVAL
            ):
                if count_manager.entries > 0:
                    insert_count(
                        camera_id,
                        MetricType.ENTRY,
                        "second",
                        datetime.now(),
                        count_manager.entries
                    )
                    count_manager.entries = 0

                if count_manager.exits > 0:
                    insert_count(
                        camera_id,
                        MetricType.EXIT,
                        "second",
                        datetime.now(),
                        count_manager.exits
                    )
                    count_manager.exits = 0

                if count_manager.moving:
                    insert_count(
                        camera_id,
                        MetricType.MOVING,
                        "second",
                        count_manager.last_camera_movement_time,
                        int(count_manager.moving)
                    )
                    count_manager.moving = False

                    start_loop = False
                    run_passed_time = time.time()

                if count_manager.suspicious:
                    insert_count(
                        camera_id,
                        MetricType.SUSPICIOUS,
                        "second",
                        count_manager.last_suspicious_time,
                        int(count_manager.suspicious)
                    )
                    count_manager.suspicious = False

                    start_loop = False
                    run_passed_time = time.time()

                count_manager.reset_flags()
                time_passed = time.time()

            # optional viz
            if Config.VISUALIZE:
                vis = frame.copy()
                vis = cv2.resize(vis, Config.VISUALIZE_FRAME_SIZE)
                draw_detections(vis, current_objs)
                draw_tracks(vis, tracks)
                if display_frame(vis, count_manager):
                    break

            # print(f"[Frame {frame_counter}] processed in {(time.time() - start_time):.3f}s")
        else:
            print("Pausing as there is movement/suspicion")
            if (time.time() - run_passed_time) >= Config.MOVING_DELAY:
                start_loop = True
            else:
                time.sleep(1)

    print({
        "camera_id": camera_id,
        "entries": count_manager.entries,
        "exits": count_manager.exits,
        "moving": count_manager.moving,
        "suspicious": count_manager.suspicious,
    })


if __name__ == "__main__":
    args = parse_args()

    # Patch Config class with any CLI overrides
    for name, default in vars(Config).items():
        if name.isupper() and hasattr(args, name.lower()):
            setattr(Config, name, getattr(args, name.lower()))

    # And finally, run
    cap = cv2.VideoCapture(args.filename)
    run(cap, args.camera_id)
    cap.release()
    cv2.destroyAllWindows()
