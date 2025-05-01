#!/usr/bin/env python3
import argparse
from datetime import timezone, datetime
import json
from pathlib import Path
import time
from uuid import uuid4

import cv2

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
from orangepicounter.helpers.image import downscale_antialiased, serialize_opencv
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

    tracks = {}
    countdowns = {}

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
        # update_counts(tracks, count_manager)
        tracks_to_remove = update_counts(tracks, count_manager)
        for tid in tracks_to_remove:
            tracks.pop(tid, None)
            countdowns.pop(tid, None)

        # store to database
        if (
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
                    10.0, 
                    (frame.shape[1], frame.shape[0]),
                )

                if not file_out.isOpened():
                    raise RuntimeError(f"Failed to open video writer for {camera_id}")
            file_out.write(frame)
        else:
            if file_out is not None:
                print(f"Stopping video recording for {camera_id}")
                file_out.release()
                file_out = None

        # optional viz
        if localdebug or get_shouldvisualize(camera_id):
            # vis = downscale_antialiased(frame, Config.VISUALIZE_FRAME_SIZE)
            vis = cv2.cvtColor(processed_frame, cv2.COLOR_GRAY2BGR)
            
            draw_detections(vis, current_objs)
            draw_tracks(vis, tracks)

            # 1) after drawing your detections and tracks, but before display_frame:
            # get current timezone.utc time as string
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S utc")

            # 2) now continue with your display and debug-frame logic:
            vis = display_frame(vis, count_manager.total_entries, count_manager.total_exits, timestamp)
            set_debugframe(camera_id, datetime.now(timezone.utc), serialize_opencv(vis))

            if localdebug:
                cv2.imshow("vis", vis)
                key = cv2.waitKey(0) & 0xFF
                if key == ord('q'):
                    break

            # print(f"[Frame {frame_counter}] processed in {(time.time() - start_time):.3f}s")

    store_db_periodically(count_manager=count_manager, camera_id=camera_id)

    print("out of counting loop. total counts:")
    print(f"- entries: {count_manager.entries}, total: {count_manager.total_entries}")
    print(f"- exits: {count_manager.exits}, total: {count_manager.total_exits}")

    return {
        "entries": count_manager.total_entries,
        "exits": count_manager.total_exits,
        "moving": count_manager.moving,
    }

    # print({
    #     "camera_id": camera_id,
    #     "entries": count_manager.entries,
    #     "exits": count_manager.exits,
    #     "moving": count_manager.moving,
    #     "suspicious": count_manager.suspicious,
    # })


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
            "second",
            datetime.now(timezone.utc),
            count_manager.entries
        )
        count_manager.entries = 0

    if count_manager.exits > 0:
        insert_count(
            camera_id,
            MetricType.EXIT,
            "second",
            datetime.now(timezone.utc),
            count_manager.exits
        )
        count_manager.exits = 0

    if count_manager.moving:
        # insert_count(
        #     camera_id,
        #     MetricType.MOVING,
        #     "second",
        #     count_manager.last_camera_movement_time,
        #     int(count_manager.moving)
        # )
        set_movement(camera_id, True)
        count_manager.moving = False
        status = 1

    if count_manager.suspicious:
        # insert_count(
        #     camera_id,
        #     MetricType.SUSPICIOUS,
        #     "second",
        #     count_manager.last_suspicious_time,
        #     int(count_manager.suspicious)
        # )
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
