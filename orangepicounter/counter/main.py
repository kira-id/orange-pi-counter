from math import radians
from uuid import uuid4
import cv2
import time
import numpy as np
from orangepicounter.config import Config
from orangepicounter.utils import CountManager
from orangepicounter.counter.processing import process_video_frame
from orangepicounter.counter.tracking import update_counts, calculate_object_matching_cost
from orangepicounter.counter.visualization import draw_detections, draw_tracks, display_frame

def main():
    filename = './recordings/kutamekar_bawah.mp4'
    cap = cv2.VideoCapture(filename)

    bg_sub = cv2.createBackgroundSubtractorMOG2(
        history=Config.BACKGROUND_HISTORY,
        varThreshold=Config.BACKGROUND_VAR_THRESHOLD,
        detectShadows=Config.BACKGROUND_DETECT_SHADOWS
    )

    tracks = {}
    countdowns = {}
    count_manager = CountManager()
    frame_counter = 0
    border_size = (
        int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[0]),
        int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[1])
    )

    while cap.isOpened():
        start_time = time.time()
        ret, frame = cap.read()
        if not ret:
            break
        frame_counter += 1

        processed, current_objs, movement_ratio = process_video_frame(
            frame, bg_sub, frame_counter
        )

        if frame_counter < Config.INITIAL_SKIP_FRAMES:
            continue

        if movement_ratio > Config.MOVEMENT_RATIO_THRESHOLD:
            print("Camera is moving (movement_ratio =", movement_ratio, ")")
            continue

        # Object matching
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

            for obj_idx, obj in enumerate(current_objs):
                if obj_idx not in matched_objs:
                    tid = str(uuid4())
                    tracks[tid] = [obj]
                    countdowns[tid] = Config.MAX_COUNTDOWN

            for track_idx, tid in enumerate(track_ids):
                if track_idx not in matched_tracks:
                    countdowns[tid] -= 1
                    if countdowns[tid] <= 0:
                        del tracks[tid]
                        del countdowns[tid]

        elif current_objs:
            for obj in current_objs:
                tid = str(uuid4())
                tracks[tid] = [obj]
                countdowns[tid] = Config.MAX_COUNTDOWN

        if not current_objs:
            for tid in list(tracks.keys()):
                countdowns[tid] -= 1
                if countdowns[tid] <= 0:
                    del tracks[tid]
                    del countdowns[tid]

        # Update counts and remove completed tracks
        tracks_to_remove = update_counts(tracks, border_size, count_manager)
        for tid in tracks_to_remove:
            if tid in tracks:
                del tracks[tid]
            if tid in countdowns:
                del countdowns[tid]

        # Visualization
        if Config.VISUALIZE:
            vis = frame.copy()
            draw_detections(vis, current_objs)
            draw_tracks(vis, tracks)
            if display_frame(vis, border_size, count_manager):
                break

        print(f"Frame {frame_counter} processed in {time.time() - start_time:.3f}s")

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()
