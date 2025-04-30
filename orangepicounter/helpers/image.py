import base64
import cv2
import numpy as np


def serialize_opencv(
    frame: cv2.Mat
):
    # Encode the Mat to JPG in memory
    success, jpg_bytes = cv2.imencode('.jpg', frame)
    if not success:
        raise RuntimeError("Failed to encode frame as PNG")

    # Base64-encode the PNG bytes to a str
    b64_str = base64.b64encode(jpg_bytes.tobytes()).decode('ascii')

    return b64_str

def deserialize(opencv_str: str) -> cv2.Mat:
    # Decode the base64 string to bytes
    jpg_bytes = base64.b64decode(opencv_str)

    # Convert the bytes back to a numpy array
    jpg_array = np.frombuffer(jpg_bytes, dtype=np.uint8)

    # Decode the numpy array to an OpenCV image
    frame = cv2.imdecode(jpg_array, cv2.IMREAD_COLOR)

    return frame

def downscale_antialiased(img, target_size):
    # Original dimensions
    h, w = img.shape[:2]
    target_w, target_h = target_size
    
    # Scaling factors
    scale_x = target_w / w
    scale_y = target_h / h
    
    # Calculate sigma based on scaling factors (anti-aliasing)
    # sigma_x = 0.5 / scale_x
    # sigma_y = 0.5 / scale_y
    
    # Apply Gaussian blur to reduce noise and aliasing
    # blurred = cv2.GaussianBlur(img, (0, 0), sigmaX=sigma_x, sigmaY=sigma_y)
    
    # Resize using INTER_AREA interpolation
    resized = cv2.resize(img, target_size, interpolation=cv2.INTER_AREA)
    
    return resized
