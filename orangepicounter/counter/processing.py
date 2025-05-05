# counter/processing.py  (or wherever you keep these)
from math import radians, tan
import cv2
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from orangepicounter.config import Config
from orangepicounter.helpers.image import downscale_antialiased

def find_dominant_direction_jit(cropped_img, width, height, degree_step, shift_ratio):
    max_line_strength = 0.0
    best_angle = 0.0
    best_x_offset = 0
    best_y_offset = 0

    # Calculate dynamic threshold based on image size and content
    avg_pixel_value = np.mean(cropped_img)
    strength_threshold = avg_pixel_value * height * 0.7  # Empirical threshold

    # Calculate step sizes based on shift_ratio (fraction of width/height)
    x_step = max(1, int(width * shift_ratio))
    y_step = max(1, int(height * shift_ratio))

    # Priority 1: Check strong vertical lines (90 degrees)
    for x_offset in range(0, width, x_step):
        strength = float(np.sum(cropped_img[:, x_offset]))
        
        # Only update if significantly stronger than current best
        if strength > max_line_strength or (strength > strength_threshold and strength > max_line_strength):
            max_line_strength = strength
            best_angle = 90
            best_x_offset = x_offset
            best_y_offset = 0

    # Priority 2: Check horizontal lines (0 degrees) if no strong vertical found
    for y_offset in range(0, height, y_step):
        strength = float(np.sum(cropped_img[y_offset, :]))
        
        if strength > max_line_strength * 1.1 or (strength > strength_threshold and strength > max_line_strength):
            max_line_strength = strength
            best_angle = 0
            best_x_offset = 0
            best_y_offset = y_offset

    # Priority 3: Check other angles if no strong horizontal/vertical found
    for angle in range(degree_step, 180, degree_step):
        if angle in (0, 90):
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
            while 0 <= current_x < width and 0 <= y_pos < height:
                strength += cropped_img[int(y_pos), int(current_x)]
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
                while 0 <= current_x < width and 0 <= y_pos < height:
                    strength += cropped_img[int(y_pos), int(current_x)]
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

i = 0

def process_contour(cnt, gaussian, bg_img, border_x, border_y):
    global i

    full_w, full_h = Config.FRAME_SIZE
    
    # Area check using ratio
    min_area = Config.MIN_CONTOUR_AREA_RATIO
    area = cv2.contourArea(cnt) / (full_w * full_h)
    if area < min_area:
        return None

    x, y, w, h = cv2.boundingRect(cnt)
    x0 = x - border_x
    y0 = y - border_y

    # Skip if completely outside frame (no clipping)
    if x0 + w <= 0 or y0 + h <= 0 or x0 >= full_w or y0 >= full_h:
        return None

    # Width/height ratio checks, both width and height has to be more than the ratio
    # if (w / full_w) > Config.MAX_CONTOUR_WIDTH_RATIO and (h / full_h) > Config.MAX_CONTOUR_HEIGHT_RATIO:
    #     return None

    # Extract patches with guaranteed matching dimensions
    movement_patch = gaussian[y:y+h, x:x+w].astype(np.float32)
    bg_patch = bg_img[y:y+h, x:x+w].astype(np.float32)

    # Now safe to compute difference
    movement = movement_patch - bg_patch
    cv2.imwrite(f"examples/movement{i}.png", np.maximum(0, movement).astype(np.uint8))
    i += 1
    movement = movement / 255.

    # this represents shadow, reject shadow
    if (movement.sum() / movement.size) < 0.0:
        return None

    angle, x_off, y_off, _ = find_dominant_direction_jit(
        movement, w, h,
        Config.LINE_ANGLE_STEP,
        Config.LINE_SHIFT_STEP_RATIO
    )

    # Normalized coordinates (relative to full frame)
    center_x = (x0 + w/2) / full_w
    center_y = (y0 + h/2) / full_h
    size_w = w / full_w
    size_h = h / full_h

    line_x = (x0 + x_off) / full_w
    line_y = (y0 + y_off) / full_h

    return {
        "center": np.array((center_x, center_y)),
        "size": (size_w, size_h),
        "area": area,
        "angle": angle,
        "world_coords": np.array((center_x - size_w/2, center_y - size_h/2)),
        "line_start": (line_x, line_y)
    }

def process_frame(frame, bg_subtractor):
    gray    = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    resized = downscale_antialiased(gray, Config.FRAME_SIZE)

    border_x = int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[0])
    border_y = int(Config.FRAME_EXTENSION_RATIO * Config.FRAME_SIZE[1])

    # denoised = cv2.fastNlMeansDenoising(
    #     resized,
    #     h=7,
    #     templateWindowSize=5,
    #     searchWindowSize=15
    # )

    extended = cv2.copyMakeBorder(
        resized,
        border_y, border_y, border_x, border_x,
        cv2.BORDER_REPLICATE
    )

    blurred   = cv2.medianBlur(extended, Config.GAUSSIAN_BLUR_KERNEL_SIZE)
    blurred = cv2.GaussianBlur(
        blurred,
        (Config.GAUSSIAN_BLUR_KERNEL_SIZE,)*2,
        Config.GAUSSIAN_BLUR_STD
    )
    # blurred = extended

    # blurred = extended
    # blurred = cv2.bilateralFilter(
    #     src=median,
    #     d=5,                   # Reduced pixel neighborhood (original: 9)
    #     sigmaColor=50,         # Lower color sigma for small images
    #     sigmaSpace=50           # Matches spatial sigma
    # )

    fg_mask = bg_subtractor.apply(blurred)
    bg_img = bg_subtractor.getBackgroundImage()
    if bg_img is None:
        bg_img = np.zeros_like(blurred)

    # apply the erode to filter out the motion blur
    movement = blurred.astype(np.float32) - bg_img.astype(np.float32)
    movement = np.maximum(0, movement)
    
    movement[fg_mask <= 0] = 0
    # movement = movement / movement.max() * 255.0
    movement = movement.astype(np.uint8)

    # blur the frame to remove noise
    movement = cv2.GaussianBlur(
        movement,
        (Config.GAUSSIAN_BLUR_KERNEL_SIZE,)*2,
        Config.GAUSSIAN_BLUR_STD
    )

    morph = cv2.dilate(
        movement,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3)),
        iterations=1)
    eroded  = cv2.erode(
        morph,
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3)),
        iterations=1)
    # eroded = movement
    
    # thresholded = eroded
    # eroded[eroded > 0] = 255
    # cv2.imshow("blurred", blurred)
    # cv2.imshow("movement", movement)
    # cv2.imshow("eroded", eroded)
    # # cv2.imshow("thresholded", thresholded)

    # cv2.waitKey(0)

    fw, fh = Config.FRAME_SIZE
    roi     = fg_mask[border_y:border_y+fh, border_x:border_x+fw]
    movement_ratio = float(roi.astype(np.float32).sum()) / (255.0 * fw * fh)

    # kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3))
    # eroded  = cv2.erode(fg_mask, 3, iterations=Config.DILATION_ITERATIONS)
    # cv2.imshow("asdf", dilated); cv2.waitKey(0)

    # # 15px horizontal kernel (expect horizontal blur)
    # kernel = cv2.getStructuringElement(
    #     cv2.MORPH_RECT, 
    #     (15, 3)  # Width matches expected blur length
    # )

    # # Blur-aligned processing
    # fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    # fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7,7)))

    contours, _ = cv2.findContours(
        eroded,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    objects = []
    with ThreadPoolExecutor(max_workers=4) as exe:
        futures = [
            exe.submit(process_contour, cnt, blurred, bg_img, border_x, border_y)
            for cnt in contours
        ]
        for f in futures:
            obj = f.result()
            if obj is not None:
                objects.append(obj)

    # the result given by process_contour is no more border_size
    birds = [bird for bird in objects if bird is not None]

    return blurred[border_y: -border_y, border_x: -border_x], birds, movement_ratio


def process_video_frame(frame, bg_subtractor, frame_counter):
    processed, current_objs, movement_ratio = process_frame(frame, bg_subtractor)

    if frame_counter < Config.INITIAL_SKIP_FRAMES:
        return processed, [], movement_ratio

    return processed, current_objs, movement_ratio
