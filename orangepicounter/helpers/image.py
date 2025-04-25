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
