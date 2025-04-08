from math import radians, tan
import cv2
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from orangepicounter.config import Config

@Config.njit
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
    if cv2.contourArea(cnt) < Config.MIN_CONTOUR_AREA:
        return None
    x, y, w, h = cv2.boundingRect(cnt)

    if (
        w / (Config.FRAME_SIZE[0] + 2 * border_x) > Config.MAX_CONTOUR_WIDTH_RATIO
        or h / (Config.FRAME_SIZE[1] + 2 * border_y) > Config.MAX_CONTOUR_HEIGHT_RATIO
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
    angle, x_off, y_off, _ = find_dominant_direction_jit(movement, w, h, Config.LINE_ANGLE_STEP, Config.LINE_SHIFT_STEP)
    line_start = (x + x_off, y + y_off)
    return {
        "center": ((x + w/2) / (Config.FRAME_SIZE[0] + 2 * border_x), (y + h/2) / (Config.FRAME_SIZE[1] + 2 * border_y)),
        "size": (w, h),
        "angle": angle,
        "world_coords": (x, y, w, h),
        "line_start": line_start
    }

def process_frame(frame, bg_subtractor):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, Config.FRAME_SIZE)
    
    border_x = int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[0])
    border_y = int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[1])
    extended = cv2.copyMakeBorder(resized, border_y, border_y, border_x, border_x, cv2.BORDER_REPLICATE)
    
    median = cv2.medianBlur(extended, Config.GAUSSIAN_BLUR_KERNEL_SIZE)
    gaussian = cv2.GaussianBlur(median, (Config.GAUSSIAN_BLUR_KERNEL_SIZE, Config.GAUSSIAN_BLUR_KERNEL_SIZE), Config.GAUSSIAN_BLUR_STD)
    
    fg_mask = bg_subtractor.apply(gaussian)
    bg_img = bg_subtractor.getBackgroundImage()
    # If background image is not ready, use a dummy background.
    if bg_img is None:
        bg_img = np.zeros_like(gaussian)

    movement_ratio = float(fg_mask[border_y:Config.FRAME_SIZE[1]-border_y, border_x:Config.FRAME_SIZE[0]-border_x].astype(np.float32).sum()) / (255.0 * Config.FRAME_SIZE[0] * Config.FRAME_SIZE[1])
    dilated = cv2.dilate(fg_mask, None, iterations=Config.DILATION_ITERATIONS)    

    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    objects = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(process_contour, cnt, gaussian, bg_img, border_x, border_y) for cnt in contours]
        for future in futures:
            result = future.result()
            if result is not None:
                objects.append(result)
    
    return median, objects, movement_ratio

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
    """
    processed, current_objs, movement_ratio = process_frame(frame, bg_subtractor)

    # Skip initial frames for background stabilization
    if frame_counter < Config.INITIAL_SKIP_FRAMES:
        return processed, [], movement_ratio

    return processed, current_objs, movement_ratio
