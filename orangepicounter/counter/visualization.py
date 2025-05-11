import cv2
from orangepicounter.config import Config


def draw_detections(vis, current_objs):
    """
    Draw current detections (primary visualization)
    """
    orig_h, orig_w = vis.shape[:2]
    
    for obj in current_objs:
        x = int(obj["center"][0] * orig_w)
        y = int(obj["center"][1] * orig_h)
        w = int(obj["size"][0] * orig_w)
        h = int(obj["size"][1] * orig_h)

        # Draw detection rectangle
        cv2.rectangle(vis, (x - w // 2, y - h // 2), (x + w // 2, y + h // 2), 
                     Config.RECTANGLE_COLORS['current'], 2)

        # Draw ID label
        if 'id' in obj:
            cv2.putText(vis, f"D{obj['id']}", (x, y - 5), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, 
                        Config.RECTANGLE_COLORS['current'], 1)

        # Draw direction arrow from line_start to center
        if 'line_start' in obj and 'center' in obj:
            line_start = obj["line_start"]
            center = obj["center"]

            start_pt = (int(line_start[0] * orig_w), int(line_start[1] * orig_h))
            end_pt = (int(center[0] * orig_w), int(center[1] * orig_h))

            cv2.line(
                vis,
                start_pt,
                end_pt,
                Config.RECTANGLE_COLORS.get('direction', (0, 255, 255)),  # yellow fallback
                2
            )


def draw_tracks(vis, tracks, current_ids=None):
    """
    Draw tracked objects (secondary visualization)
    
    Args:
        current_ids: Set of IDs currently detected (to avoid duplicate drawing)
    """
    orig_h, orig_w = vis.shape[:2]
    
    for tid, history in tracks.items():
        if not history or (current_ids and tid in current_ids):
            continue  # Skip if no history or already drawn as detection
            
        size = history[-1]["size"]
        coords = history[-1]["center"] - size / 2.0  # Adjust for size
        x = int(coords[0] * orig_w)
        y = int(coords[1] * orig_h)
        w = int(size[0] * orig_w)
        h = int(size[1] * orig_h)

        # Offset tracked objects slightly (10% of width/height)
        offset_x = 0
        offset_y = 0

        # Dashed red rectangle for tracks
        draw_dashed_rectangle(vis, 
                            (x-offset_x, y-offset_y), 
                            (x + w + offset_x, y + h + offset_y),
                            # Config.RECTANGLE_COLORS['tracked'],
                            uuid_to_bgr(tid),  # Use UUID for color 
                            thickness=2, dash_length=2)

        # Track ID text at center
        cv2.putText(vis, f"T{tid[:6]}", (x + w//2, y + h//2), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.2,
                    Config.RECTANGLE_COLORS['tracked'], 1)


def draw_dashed_rectangle(img, pt1, pt2, color, thickness=1, dash_length=10):
    """Helper function to draw dashed rectangles"""
    x1, y1 = pt1
    x2, y2 = pt2
    
    # Draw horizontal lines
    for x in range(x1, x2, dash_length*2):
        cv2.line(img, (x, y1), (min(x+dash_length, x2), y1), color, thickness)
        cv2.line(img, (x, y2), (min(x+dash_length, x2), y2), color, thickness)
    
    # Draw vertical lines
    for y in range(y1, y2, dash_length*2):
        cv2.line(img, (x1, y), (x1, min(y+dash_length, y2)), color, thickness)
        cv2.line(img, (x2, y), (x2, min(y+dash_length, y2)), color, thickness)

def uuid_to_bgr(uuid_str):
    hex_str = uuid_str.replace('-', '')
    uuid_bytes = bytes.fromhex(hex_str)
    
    # Split into non-overlapping segments
    b_bytes = uuid_bytes[:6]    # First 6 bytes for B
    g_bytes = uuid_bytes[6:11]  # Next 5 bytes for G
    r_bytes = uuid_bytes[11:]   # Last 5 bytes for R
    
    # Mix bytes with XOR + rotation for each channel
    def mix(channel_bytes, rotate_bits):
        result = 0
        for byte in channel_bytes:
            result ^= byte
            # Rotate left to spread bits
            result = ((result << rotate_bits) | (result >> (8 - rotate_bits))) & 0xFF
        return result
    
    b = mix(b_bytes, 3)  # B uses rotation by 3 bits
    g = mix(g_bytes, 5)  # G uses rotation by 5 bits
    r = mix(r_bytes, 7)  # R uses rotation by 7 bits
    
    # # Ensure minimum contrast (difference >= 32)
    # def adjust(value, modifier):
    #     return (value + modifier) % 256
    
    # if abs(b - g) < 32 or abs(g - r) < 32 or abs(b - r) < 32:
    #     # Use remaining UUID bytes to perturb values deterministically
    #     perturb = uuid_bytes[0] ^ uuid_bytes[-1]  # Example perturbation
    #     b = adjust(b, perturb)
    #     g = adjust(g, perturb ^ 0x55)
    #     r = adjust(r, perturb ^ 0xAA)
    
    return (b, g, r)

def display_frame(vis, total_entry, total_exit, timestamp, margin_px = 10):
    # vis is the full BGR frame; we no longer crop by border_size

    # h, w = vis.shape[:2]

    # Compute pixel y‐positions for the top and bottom ratio lines
    # y_bottom = int((1 - Config.BORDER_PROXIMITY_BOTTOM_RATIO) * h)

    # Draw the lines across the full width
    # cv2.line(vis, (0, y_bottom), (w, y_bottom), (255, 255, 255), 1)

    # Draw counters at the configured pixel position
    cv2.putText(vis,
                f"IN: {total_entry}",
                (margin_px, margin_px),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.2,
                Config.RECTANGLE_COLORS['current'],
                1)

    cv2.putText(vis,
                f"OUT: {total_exit}",
                (margin_px, margin_px * 2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.2,
                Config.RECTANGLE_COLORS['tracked'],
                1)

    # compute the bottom-left corner of the text
    text_x = margin_px
    text_y = vis.shape[0] - margin_px  # vis.shape[0] is the image height

    # put the text on the image
    cv2.putText(vis,
                timestamp,
                (text_x, text_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.2,
                (0, 255, 255),
                1,
                lineType=cv2.LINE_AA)

    # cv2.imshow('Tracking', vis)
    # # return True if 'q' pressed
    # return (cv2.waitKey(1) & 0xFF) == ord('q')
    return vis
