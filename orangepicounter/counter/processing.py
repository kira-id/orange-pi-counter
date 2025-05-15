# counter/processing.py  (or wherever you keep these)
from math import radians, tan
import cv2
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from orangepicounter.config import Config
from orangepicounter.helpers.image import downscale_antialiased

def find_dominant_direction(cropped_img, width, height, degree_step, shift_ratio):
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
        print("No strong line found, using default values.")
        return 90, width / 2.0, height / 2.0, 0.0  # Return invalid result if no strong line found

    return best_angle, best_x_offset, best_y_offset, max_line_strength

def process_contour(cnt, extended, bg_img, fg_mask):
    full_w, full_h = Config.FRAME_SIZE
    
    # Area check using ratio
    area = cv2.contourArea(cnt) / (full_w * full_h)
    if area < Config.MIN_CONTOUR_AREA_RATIO:
        return None

    x, y, w, h = cv2.boundingRect(cnt)
    x0 = x
    y0 = y

    # Skip if completely outside frame (no clipping)
    if x0 + w <= 0 or y0 + h <= 0 or x0 >= full_w or y0 >= full_h:
        return None

    # Width/height ratio checks, both width and height has to be more than the ratio
    # if (w / full_w) > Config.MAX_CONTOUR_WIDTH_RATIO and (h / full_h) > Config.MAX_CONTOUR_HEIGHT_RATIO:
    #     return None

    # Extract patches with guaranteed matching dimensions
    movement_patch = (
        extended[y:y+h, x:x+w].astype(np.float32)
        - bg_img[y:y+h, x:x+w].astype(np.float32)
    )
    movement_patch = movement_patch
    movement_patch[fg_mask[y:y+h, x:x+w] == 0] = 0

    if movement_patch.sum() < 0.0:
        # print(movement_patch.sum())
        return None
    
    # movement_patch = np.maximum(0, movement_patch)
    # movement_patch = movement_patch / movement_patch.max()

    # this represents shadow, reject shadow
    # cv2.imshow("movement_patch", movement_patch.astype(np.uint8))
    # cv2.waitKey(0)
    # print()
    # print(movement_patch.max())
    # print(movement_patch.min())
    # print(movement_patch.sum() / np.count_nonzero(movement_patch))
    # print()

    # angle, x_off, y_off, _ = find_dominant_direction(
    #     movement_patch, w, h,
    #     Config.LINE_ANGLE_STEP,
    #     Config.LINE_SHIFT_STEP_RATIO
    # )

    # Normalized coordinates (relative to full frame)
    center_x = (x0 + w/2) / full_w
    center_y = (y0 + h/2) / full_h
    size_w = w / full_w
    size_h = h / full_h

    # line_x = (x0 + x_off) / full_w
    # line_y = (y0 + y_off) / full_h

    epsilon = 0.01
    
    if center_y + size_h / 2 >= 1.0 - epsilon:
        extension = Config.FRAME_EXTENSION_RATIO
        if size_h + extension < size_w:
            extension = size_w - size_h

        center_y += extension / 2.0
        size_h += extension
    elif center_y - size_h / 2 <= 0.0 + epsilon:
        extension = Config.FRAME_EXTENSION_RATIO
        if size_h + extension < size_w:
            extension = size_w - size_h

        center_y -= extension / 2.0
        size_h += extension

    if center_x + size_w / 2 >= 1.0 - epsilon:
        extension = Config.FRAME_EXTENSION_RATIO
        if size_w + extension < size_h:
            extension = size_h - size_w

        center_x += extension / 2.0
        size_w += extension
    elif center_x - size_w / 2 <= 0.0 + epsilon:
        extension = Config.FRAME_EXTENSION_RATIO
        if size_w + extension < size_h:
            extension = size_h - size_w

        center_x -= extension / 2.0
        size_w += extension
        
    return {
        "center": np.array((center_x, center_y)),
        "size": np.array((size_w, size_h)),
        "area": area,
        # "angle": angle,
        # "world_coords": np.array((center_x - size_w/2, center_y - size_h/2)),
        # "line_start": (line_x, line_y),
    }


# clahe = cv2.createCLAHE(
#     clipLimit=Config.CLAHE_CLIP_LIMIT,
#     tileGridSize=(Config.CLAHE_TILE_GRID_SIZE, Config.CLAHE_TILE_GRID_SIZE)
# )

def process_frame(frame, bg_subtractor):
    gray    = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    resized = downscale_antialiased(gray, Config.FRAME_SIZE)

    # reduce noise
    # resized = cv2.fastNlMeansDenoising(
    #     resized,
    #     h=Config.FASTNL_MEANS_DENOISING_H,
    #     templateWindowSize=Config.FASTNL_MEANS_DENOISING_TEMPLATE_WINDOW_SIZE,
    #     searchWindowSize=Config.FASTNL_MEANS_DENOISING_SEARCH_WINDOW_SIZE,
    # )

    # resized = cv2.medianBlur(resized, Config.GAUSSIAN_BLUR_KERNEL_SIZE)
    # resized = cv2.GaussianBlur(
    #     resized,
    #     (Config.GAUSSIAN_BLUR_KERNEL_SIZE,)*2,
    #     Config.GAUSSIAN_BLUR_STD
    # )

    fg_mask = bg_subtractor.apply(resized, learningRate=Config.BACKGROUND_LEARNING_RATE)
    bg_img = bg_subtractor.getBackgroundImage()
    # bg_img = bg_img[:, :, 0]  # Get the first channel (BGR to Gray)

    if bg_img is None:
        bg_img = np.zeros_like(resized)

    # fg_mask = cv2.dilate(
    #     fg_mask,
    #     cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3)),
    #     iterations=Config.DILATION_ITERATIONS)
    # fg_mask  = cv2.erode(
    #     fg_mask,
    #     cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3)),
    #     iterations=Config.EROSION_ITERATIONS)

    # blur the frame to remove noise
    # fg_mask = cv2.medianBlur(fg_mask, Config.GAUSSIAN_BLUR_KERNEL_SIZE)
    # fg_mask = cv2.GaussianBlur(
    #     fg_mask,
    #     (Config.GAUSSIAN_BLUR_KERNEL_SIZE,)*2,
    #     Config.GAUSSIAN_BLUR_STD
    # )

    fw, fh = Config.FRAME_SIZE
    roi     = fg_mask[:fh, :fw]
    movement_ratio = float(roi.astype(np.float32).sum()) / (255.0 * fw * fh)

    if movement_ratio > Config.MOVEMENT_RATIO_THRESHOLD:
        # if the movement ratio is too high, we can skip the frame
        return None, [], movement_ratio

    contours, _ = cv2.findContours(
        fg_mask,
        cv2.RETR_EXTERNAL,
        cv2.RETR_TREE
    )

    objects = []
    with ThreadPoolExecutor(max_workers=2) as exe:
        futures = [
            exe.submit(process_contour, cnt, resized, bg_img, fg_mask)
            for cnt in contours
        ]
        objects = [f.result() for f in futures]
        objects = [obj for obj in objects if obj is not None]

    # for cnt in contours:
    #     obj = process_contour(cnt, ori_movement, border_x, border_y)
    #     if obj is not None:
    #         objects.append(obj)

    return resized, objects, movement_ratio


def process_video_frame(frame, bg_subtractor, frame_counter):
    processed, current_objs, movement_ratio = process_frame(frame, bg_subtractor)

    if frame_counter < Config.INITIAL_SKIP_FRAMES:
        return processed, [], movement_ratio

    return processed, current_objs, movement_ratio
