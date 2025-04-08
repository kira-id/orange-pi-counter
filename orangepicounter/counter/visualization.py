import cv2
import numpy as np
from orangepicounter.config import Config

def draw_detections(vis, current_objs):
    for obj in current_objs:
        x, y, w, h = obj["world_coords"]
        cv2.rectangle(vis, (x, y), (x+w, y+h), Config.RECTANGLE_COLORS['current'], 2)
        start = obj["line_start"]
        end = (int(start[0] + 50 * np.cos(np.radians(obj["angle"]))), 
               int(start[1] - 50 * np.sin(np.radians(obj["angle"]))))
        cv2.line(vis, start, end, (255, 255, 255), 1)

def draw_tracks(vis, tracks):
    for tid, hist in tracks.items():
        if hist:
            x, y, w, h = hist[-1]["world_coords"]
            cv2.rectangle(vis, (x, y), (x+w, y+h), Config.RECTANGLE_COLORS['tracked'], 1)
            cv2.putText(vis, tid[:6], (x+w//2, y+h//2), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 1)

def display_frame(vis, border_size, count_manager):
    if Config.VISUALIZE:
        vis = vis[border_size[1]:border_size[1] + Config.FRAME_SIZE[1], 
                 border_size[0]:border_size[0] + Config.FRAME_SIZE[0]]
        
        cv2.putText(vis, f"IN: {count_manager.entries}", 
                   Config.COUNTER_POSITION, 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)
        
        cv2.putText(vis, f"OUT: {count_manager.exits}", 
                   (Config.COUNTER_POSITION[0], Config.COUNTER_POSITION[1] + 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)
        
        cv2.imshow('Tracking', vis)
        return cv2.waitKey(1) & 0xFF == ord('q')
    return False
