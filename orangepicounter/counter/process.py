import cv2
import numpy as np
from collections import defaultdict
from math import radians, degrees, atan2, tan
from uuid import uuid4
import time
from concurrent.futures import ThreadPoolExecutor
import sys

# Replace Numba’s njit with a dummy decorator for PyPy
try:
    if sys.implementation.name == "pypy":
        raise ImportError("Using PyPy, disabling Numba")
    from numba import njit
except ImportError:
    def njit(func):
        return func

# OpenCV optimizations
cv2.setUseOptimized(True)
cv2.setNumThreads(4)

# Constants
BACKGROUND_HISTORY = 600
BACKGROUND_VAR_THRESHOLD = 80
BACKGROUND_DETECT_SHADOWS = False
GAUSSIAN_BLUR_KERNEL_SIZE = 5
GAUSSIAN_BLUR_STD = 5
DILATION_ITERATIONS = 1
VISUALIZE = False

# object detection
MIN_CONTOUR_AREA = 400
MAX_CONTOUR_WIDTH_RATIO = 0.8
MAX_CONTOUR_HEIGHT_RATIO = 0.8

MAX_COUNTDOWN = 1
MAX_TRACK_COST = 4.0  # Updated cost threshold
FRAME_EXTENSION_RATIO = 1.0 / 6.0
RECTANGLE_COLORS = {
    'current': (0, 255, 0),
    'tracked': (0, 0, 255)
}
LINE_ANGLE_STEP = 30
LINE_SHIFT_STEP = 7
MOVEMENT_RATIO_THRESHOLD = 0.2

# Counting constants
MIN_TRACK_LENGTH = 3
BORDER_PROXIMITY_BOTTOM = 30  # pixels
BORDER_PROXIMITY_TOP = 60  # pixels
DIRECTION_THRESHOLD = 20  # degrees
COUNTER_POSITION = (10, 30)
FRAME_SIZE = (320, 180)  # Original frame size before extension

# New constants for human detection and initial frames
HUMAN_SPEED_THRESHOLD = 8.0      # pixels per frame; objects moving slower than this are likely human
HUMAN_SPEED_EVAL_FRAMES = 3       # number of consecutive frames to evaluate speed
INITIAL_SKIP_FRAMES = 10          # number of initial frames to skip detection/counting

# Tolerance factors for robust extreme checks and size trend.
EXTREME_TOL = 0.03       # Allow a 3% tolerance on normalized center values.
SIZE_TOL = 0.1           # Allow a 10% tolerance for size trend.

# State management
class CountManager:
    def __init__(self):
        self.entries = 0
        self.exits = 0
        self.counted_tracks = set()

count_manager = CountManager()

def calculate_angle_distance(angle1, angle2):
    return (abs(angle1 - angle2) % 90) / 90

def distance_to_virtual_line(point, origin, angle):
    angle_rad = radians(angle)
    return abs(
        (point[0] - origin[0]) * np.sin(angle_rad) -
        (point[1] - origin[1]) * np.cos(angle_rad)
    )

def calculate_object_matching_cost(track_history, detection):
    epsilon = 1e-6  # Prevent division by zero
    last_track = track_history[-1]
    
    # Compute robust velocity and predicted position
    if len(track_history) >= 2:
        velocities = []
        weights = []
        for i in range(1, len(track_history)):
            prev = track_history[i-1]["center"]
            current = track_history[i]["center"]
            dt = len(track_history) - i
            velocities.append((
                (current[0] - prev[0]) * dt,
                (current[1] - prev[1]) * dt
            ))
            weights.append(dt)
        total_weight = sum(weights)
        avg_velocity = (
            sum(v[0] for v in velocities) / total_weight,
            sum(v[1] for v in velocities) / total_weight
        )
        predicted_position = (
            last_track["center"][0] + avg_velocity[0],
            last_track["center"][1] + avg_velocity[1]
        )
        position_diff = np.linalg.norm(np.array(predicted_position) - np.array(detection["center"]))
    else:
        # Fallback if not enough history
        predicted_position = last_track["center"]
        position_diff = distance_to_virtual_line(
            detection["center"],
            last_track["center"],
            last_track["angle"]
        )
    
    # Determine overall movement angle from the first track element
    if len(track_history) >= 2:
        movement_vector = np.array(last_track["center"]) - np.array(track_history[0]["center"])
        movement_angle = degrees(atan2(movement_vector[1], movement_vector[0])) % 180
    else:
        movement_angle = last_track["angle"]
    
    angle_diff = calculate_angle_distance(movement_angle, detection["angle"])
    
    # Compute border sizes and full frame resolution
    border_x = int(FRAME_EXTENSION_RATIO * FRAME_SIZE[0])
    border_y = int(FRAME_EXTENSION_RATIO * FRAME_SIZE[1])
    full_width = FRAME_SIZE[0] + 2 * border_x
    full_height = FRAME_SIZE[1] + 2 * border_y
    
    # Extract bbox dimensions from last_track's world_coords: (x, y, w, h)
    _, _, bbox_w, bbox_h = last_track["world_coords"]
    
    # Decide normalization based on movement direction:
    # If movement_angle is near horizontal (<45 or >135), use width; otherwise, use height.
    if movement_angle < 45 or movement_angle > 135:
        norm_size = bbox_w / (full_width + epsilon)
    else:
        norm_size = bbox_h / (full_height + epsilon)
    
    # The positional cost is now normalized by the dimension parallel to motion.
    cost_pos = position_diff / (norm_size + epsilon)
    
    # Combine the cost components with the angular difference.
    cost = cost_pos + angle_diff * 2
    return cost

@njit
def find_dominant_direction_jit(cropped_img, width, height, degree_step, shift_steps):
    max_line_strength = 0.0
    best_angle = 0.0
    best_x_offset = 0
    best_y_offset = 0
    
    # Calculate dynamic threshold based on image size and content
    avg_pixel_value = np.mean(cropped_img)
    strength_threshold = avg_pixel_value * height * 0.7  # Empirical threshold
    
    x_step = max(1, int(width / shift_steps))
    y_step = max(1, int(height / shift_steps))

    # Priority 1: Check strong vertical lines (90 degrees)
    for x_offset in range(0, width, x_step):
        strength = 0.0
        for y in range(height):
            strength += cropped_img[y, x_offset]
        
        # Only update if significantly stronger than current best
        if strength > max_line_strength or (strength > strength_threshold and strength > max_line_strength):
            max_line_strength = strength
            best_angle = 90
            best_x_offset = x_offset
            best_y_offset = 0

    # Priority 2: Check horizontal lines (0 degrees) if no strong vertical found
    for y_offset in range(0, height, y_step):
        strength = 0.0
        for x in range(width):
            strength += cropped_img[y_offset, x]
        
        if strength > max_line_strength * 1.1 or (strength > strength_threshold and strength > max_line_strength):
            max_line_strength = strength
            best_angle = 0
            best_x_offset = 0
            best_y_offset = y_offset

    # Priority 3: Check other angles if no strong horizontal/vertical found
    for angle in range(degree_step, 180, degree_step):
        if angle == 0 or angle == 90:
            continue  # Already checked
        
        angle_rad = radians(angle)
        tangent = tan(angle_rad)
        if tangent == 0:
            continue
        delta = 1.0 / tangent
        
        # Check from left edge
        for y_offset in range(0, height, y_step):
            strength = 0.0
            y_pos = y_offset
            current_x = 0
            while current_x < width and y_pos < height:
                strength += cropped_img[y_pos, int(current_x)]
                current_x -= delta
                y_pos += 1
            
            if strength > max_line_strength * 1.2 or (strength > strength_threshold * 0.8 and strength > max_line_strength):
                max_line_strength = strength
                best_angle = angle
                best_x_offset = 0
                best_y_offset = y_offset

        # Check from right edge for angles < 90
        if angle < 90:
            for y_offset in range(0, height, y_step):
                strength = 0.0
                y_pos = y_offset
                current_x = width - 1
                while current_x >= 0 and y_pos < height:
                    strength += cropped_img[y_pos, int(current_x)]
                    current_x -= delta
                    y_pos += 1
                
                if strength > max_line_strength * 1.2 or (strength > strength_threshold * 0.8 and strength > max_line_strength):
                    max_line_strength = strength
                    best_angle = angle
                    best_x_offset = width - 1
                    best_y_offset = y_offset

    # Final verification - require minimum strength
    if max_line_strength < strength_threshold * 0.5:
        return 0.0, 0, 0, 0.0  # Return invalid result if no strong line found

    return best_angle, best_x_offset, best_y_offset, max_line_strength

def process_contour(cnt, gaussian, bg_img, border_x, border_y):
    if cv2.contourArea(cnt) < MIN_CONTOUR_AREA:
        return None
    x, y, w, h = cv2.boundingRect(cnt)

    if (
        w / (FRAME_SIZE[0] + 2 * border_x) > MAX_CONTOUR_WIDTH_RATIO
        or h / (FRAME_SIZE[1] + 2 * border_y) > MAX_CONTOUR_HEIGHT_RATIO
    ):
        return None

    movement_patch = gaussian[y:y+h, x:x+w]
    
    # Ensure bg_img is valid; if not, use a zero array
    if bg_img is None:
        bg_patch = np.zeros_like(movement_patch)
    else:
        bg_patch = bg_img[y:y+h, x:x+w]
    
    movement = cv2.absdiff(movement_patch, bg_patch)
    if movement.max() > 0:
        movement = (movement / movement.max() * 255).astype(np.uint8)
    angle, x_off, y_off, _ = find_dominant_direction_jit(movement, w, h, LINE_ANGLE_STEP, LINE_SHIFT_STEP)
    line_start = (x + x_off, y + y_off)
    return {
        "center": ((x + w/2) / (FRAME_SIZE[0] + 2 * border_x), (y + h/2) / (FRAME_SIZE[1] + 2 * border_y)),
        "size": (w, h),
        "angle": angle,
        "world_coords": (x, y, w, h),
        "line_start": line_start
    }

def process_frame(frame, bg_subtractor):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, FRAME_SIZE)
    
    border_x = int(FRAME_EXTENSION_RATIO * FRAME_SIZE[0])
    border_y = int(FRAME_EXTENSION_RATIO * FRAME_SIZE[1])
    extended = cv2.copyMakeBorder(resized, border_y, border_y, border_x, border_x, cv2.BORDER_REPLICATE)
    
    median = cv2.medianBlur(extended, GAUSSIAN_BLUR_KERNEL_SIZE)
    gaussian = cv2.GaussianBlur(median, (GAUSSIAN_BLUR_KERNEL_SIZE, GAUSSIAN_BLUR_KERNEL_SIZE), GAUSSIAN_BLUR_STD)
    
    fg_mask = bg_subtractor.apply(gaussian)
    bg_img = bg_subtractor.getBackgroundImage()
    # If background image is not ready, use a dummy background.
    if bg_img is None:
        bg_img = np.zeros_like(gaussian)

    movement_ratio = float(fg_mask[border_y:FRAME_SIZE[1]-border_y, border_x:FRAME_SIZE[0]-border_x].astype(np.float32).sum()) / (255.0 * FRAME_SIZE[0] * FRAME_SIZE[1])
    dilated = cv2.dilate(fg_mask, None, iterations=DILATION_ITERATIONS)    

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    objects = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(process_contour, cnt, gaussian, bg_img, border_x, border_y) for cnt in contours]
        for future in futures:
            result = future.result()
            if result is not None:
                objects.append(result)
    
    return median, objects, movement_ratio

def update_counts(tracks, border_size):
    tracks_to_remove = []
    border_x, border_y = border_size
    original_top = border_y
    original_bottom = border_y + FRAME_SIZE[1]
    
    def size_metric(obj):
        _, _, w, h = obj["world_coords"]
        return (w + h) / 2.0

    for track_id, history in tracks.items():
        if track_id in count_manager.counted_tracks or len(history) < MIN_TRACK_LENGTH:
            continue

        # Find extreme points in the track history
        min_obj = min(history, key=lambda obj: obj["center"][1])
        max_obj = max(history, key=lambda obj: obj["center"][1])
        delta_y = (max_obj["center"][1] - min_obj["center"][1]) * (FRAME_SIZE[1] + 2 * border_y)

        # Calculate size statistics
        sizes = [size_metric(obj) for obj in history]
        median_size = np.median(sizes)
        last_obj = history[-1]
        first_obj = history[0]
        last_size = size_metric(last_obj)
        first_size = size_metric(first_obj)
        
        # Determine if current position is at extreme
        is_extreme_down = abs(last_obj["center"][1] - max_obj["center"][1]) < EXTREME_TOL
        is_extreme_up = abs(last_obj["center"][1] - min_obj["center"][1]) < EXTREME_TOL

        # Get current and extreme bounding boxes
        x, y, w, h = last_obj["world_coords"]
        x_min, y_min, w_min, h_min = min_obj["world_coords"]
        x_max, y_max, w_max, h_max = max_obj["world_coords"]

        # Calculate edge positions
        current_top = y
        current_bottom = y + h
        min_top = y_min
        min_bottom = y_min + h_min
        max_top = y_max
        max_bottom = y_max + h_max

        # Exit condition (moving downward)
        if is_extreme_down:
            # Must be near bottom edge now AND have been near top edge earlier
            if (original_bottom - current_bottom < BORDER_PROXIMITY_BOTTOM and
                min_top - original_top < BORDER_PROXIMITY_TOP and
                delta_y > DIRECTION_THRESHOLD):
                # Size should be increasing (or stable)
                if last_size >= first_size * (1 - SIZE_TOL) and last_size >= median_size * (1 - SIZE_TOL):
                    count_manager.exits += 1
                    count_manager.counted_tracks.add(track_id)
                    tracks_to_remove.append(track_id)
                    continue

        # Entry condition (moving upward)
        elif is_extreme_up:
            # Must be near top edge now AND have been near bottom edge earlier
            if (current_top - original_top < BORDER_PROXIMITY_TOP and
                original_bottom - max_bottom < BORDER_PROXIMITY_BOTTOM and
                delta_y > DIRECTION_THRESHOLD):
                # Size should be decreasing (or stable)
                if last_size <= first_size * (1 + SIZE_TOL) and last_size <= median_size * (1 + SIZE_TOL):
                    count_manager.entries += 1
                    count_manager.counted_tracks.add(track_id)
                    tracks_to_remove.append(track_id)
                    continue

    return tracks_to_remove


def process_video_frame(frame, bg_subtractor, frame_counter):
    """
    Process a single video frame for object detection and tracking
    
    Args:
        frame: Input BGR frame from video capture
        bg_subtractor: Background subtractor object
        frame_counter: Current frame number
        
    Returns:
        processed: Processed grayscale frame
        current_objs: List of detected objects
        movement_ratio: Camera movement ratio
        vis: Visualization frame (if enabled)
    """
    processed, current_objs, movement_ratio = process_frame(frame, bg_subtractor)

    # Skip initial frames for background stabilization
    if frame_counter < INITIAL_SKIP_FRAMES:
        return processed, [], movement_ratio, None

    # Visualization preparation
    vis = cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR) if VISUALIZE else None
    if VISUALIZE:
        for obj in current_objs:
            x, y, w, h = obj["world_coords"]
            cv2.rectangle(vis, (x, y), (x+w, y+h), RECTANGLE_COLORS['current'], 2)
            start = obj["line_start"]
            end = (int(start[0] + 50 * np.cos(radians(obj["angle"]))), 
                   int(start[1] - 50 * np.sin(radians(obj["angle"]))))
            cv2.line(vis, start, end, (255, 255, 255), 1)

    return processed, current_objs, movement_ratio, vis


def main():
    filename = './recordings/kutamekar_bawah.mp4'
    # filename = './recordings/Atas/2025-03-26 18_31_26.mp4'
    # filename = './recordings/Atas/2025-03-26 18_26_45.mp4'
    # filename = './recordings/Atas/2025-03-26 10_18_41.mp4'
    cap = cv2.VideoCapture(filename)
    bg_sub = cv2.createBackgroundSubtractorMOG2(
        history=BACKGROUND_HISTORY,
        varThreshold=BACKGROUND_VAR_THRESHOLD,
        detectShadows=BACKGROUND_DETECT_SHADOWS
    )

    tracks = defaultdict(list)
    countdowns = {}
    frame_counter = 0

    while cap.isOpened():
        curr_time = time.time()
        ret, frame = cap.read()
        if not ret:
            break

        frame_counter += 1

        # Process frame to update background model and get movement_ratio
        processed, current_objs, movement_ratio = process_frame(frame, bg_sub)

        # For initial frames, skip detection/counting to let the background settle.
        if frame_counter < INITIAL_SKIP_FRAMES:
            continue

        # If the movement ratio exceeds the threshold, consider the camera as moving.
        if movement_ratio > MOVEMENT_RATIO_THRESHOLD:
            print("Camera is moving (movement_ratio =", movement_ratio, ")")
            continue

        vis = cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR)

        # Draw current detections
        for obj in current_objs:
            x, y, w, h = obj["world_coords"]
            cv2.rectangle(vis, (x, y), (x+w, y+h), RECTANGLE_COLORS['current'], 2)
            start = obj["line_start"]
            end = (int(start[0] + 50 * np.cos(radians(obj["angle"]))), 
                   int(start[1] - 50 * np.sin(radians(obj["angle"]))))
            cv2.line(vis, start, end, (255, 255, 255), 1)

        # Object matching with strict cost threshold enforcement
        if tracks and current_objs:
            valid_matches = []
            track_ids = list(tracks.keys())
            for obj_idx, obj in enumerate(current_objs):
                for track_idx, tid in enumerate(track_ids):
                    cost = calculate_object_matching_cost(tracks[tid], obj)
                    if cost <= MAX_TRACK_COST:
                        valid_matches.append((obj_idx, track_idx, cost))
            valid_matches.sort(key=lambda x: x[2])
            matched_objs = set()
            matched_tracks = set()
            for obj_idx, track_idx, cost in valid_matches:
                if obj_idx not in matched_objs and track_idx not in matched_tracks:
                    tid = track_ids[track_idx]
                    tracks[tid].append(current_objs[obj_idx])
                    countdowns[tid] = MAX_COUNTDOWN
                    matched_objs.add(obj_idx)
                    matched_tracks.add(track_idx)
            for obj_idx, obj in enumerate(current_objs):
                if obj_idx not in matched_objs:
                    tid = str(uuid4())
                    tracks[tid].append(obj)
                    countdowns[tid] = MAX_COUNTDOWN
            for track_idx, tid in enumerate(track_ids):
                if track_idx not in matched_tracks:
                    countdowns[tid] -= 1
                    if countdowns[tid] <= 0:
                        del tracks[tid]
                        del countdowns[tid]
        elif current_objs:
            for obj in current_objs:
                tid = str(uuid4())
                tracks[tid].append(obj)
                countdowns[tid] = MAX_COUNTDOWN

        if not current_objs:
            for tid in list(tracks.keys()):
                countdowns[tid] -= 1
                if countdowns[tid] <= 0:
                    del tracks[tid]
                    del countdowns[tid]

        border_size = (int(FRAME_EXTENSION_RATIO * FRAME_SIZE[0]), int(FRAME_EXTENSION_RATIO * FRAME_SIZE[1]))
        tracks_to_remove = update_counts(tracks, border_size)
        for tid in tracks_to_remove:
            if tid in tracks:
                del tracks[tid]
            if tid in countdowns:
                del countdowns[tid]

        print("Frame processing time: {:.3f}s".format(time.time() - curr_time))

        # Draw tracks and counters
        if VISUALIZE:
            for tid, hist in tracks.items():
                if hist:
                    x, y, w, h = hist[-1]["world_coords"]
                    cv2.rectangle(vis, (x, y), (x+w, y+h), RECTANGLE_COLORS['tracked'], 1)
                    cv2.putText(vis, tid[:6], (x+w//2, y+h//2), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)
            cv2.putText(vis, "IN: " + str(count_manager.entries), COUNTER_POSITION, cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)
            cv2.putText(vis, "OUT: " + str(count_manager.exits), (COUNTER_POSITION[0], COUNTER_POSITION[1] + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)

            cv2.imshow('Tracking', vis[border_size[1]:border_size[1] + FRAME_SIZE[1], border_size[0]:border_size[0] + FRAME_SIZE[0]])
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()


def process_video_frame(frame, bg_subtractor, frame_counter):
    """
    Process a single video frame for object detection and tracking
    
    Args:
        frame: Input BGR frame from video capture
        bg_subtractor: Background subtractor object
        frame_counter: Current frame number
        
    Returns:
        processed: Processed grayscale frame
        current_objs: List of detected objects
        movement_ratio: Camera movement ratio
        vis: Visualization frame (if enabled)
    """
    processed, current_objs, movement_ratio = process_frame(frame, bg_subtractor)

    # Skip initial frames for background stabilization
    if frame_counter < INITIAL_SKIP_FRAMES:
        return processed, [], movement_ratio, None

    # Visualization preparation
    vis = cv2.cvtColor(processed, cv2.COLOR_GRAY2BGR) if VISUALIZE else None
    if VISUALIZE:
        for obj in current_objs:
            x, y, w, h = obj["world_coords"]
            cv2.rectangle(vis, (x, y), (x+w, y+h), RECTANGLE_COLORS['current'], 2)
            start = obj["line_start"]
            end = (int(start[0] + 50 * np.cos(radians(obj["angle"]))), 
                   int(start[1] - 50 * np.sin(radians(obj["angle"]))))
            cv2.line(vis, start, end, (255, 255, 255), 1)
            
    return processed, current_objs, movement_ratio, vis
