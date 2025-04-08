import cv2

class Config:
    # Background subtraction
    BACKGROUND_HISTORY = 600
    BACKGROUND_VAR_THRESHOLD = 80
    BACKGROUND_DETECT_SHADOWS = False

    # Image processing
    GAUSSIAN_BLUR_KERNEL_SIZE = 5
    GAUSSIAN_BLUR_STD = 5
    DILATION_ITERATIONS = 1
    FRAME_EXTENSION_RATIO = 1.0 / 6.0
    FRAME_SIZE = (320, 180)

    # Bbox line detection
    LINE_ANGLE_STEP = 30
    LINE_SHIFT_STEP = 7

    # Object detection
    MIN_CONTOUR_AREA = 400
    MAX_CONTOUR_WIDTH_RATIO = 0.8
    MAX_CONTOUR_HEIGHT_RATIO = 0.8

    # Tracking
    MAX_TRACK_COST = 4.0
    MAX_COUNTDOWN = 1
    MIN_TRACK_LENGTH = 3

    # Counting
    BORDER_PROXIMITY_BOTTOM = 30
    BORDER_PROXIMITY_TOP = 60
    DIRECTION_THRESHOLD = 20
    COUNTER_POSITION = (10, 30)

    # Visualization
    VISUALIZE = True
    RECTANGLE_COLORS = {
        'current': (0, 255, 0),
        'tracked': (0, 0, 255)
    }

    # Camera motion
    MOVEMENT_RATIO_THRESHOLD = 0.2

    # Human detection
    HUMAN_SPEED_THRESHOLD = 8.0
    HUMAN_SPEED_EVAL_FRAMES = 3
    INITIAL_SKIP_FRAMES = 10

    # Tolerances
    EXTREME_TOL = 0.03
    SIZE_TOL = 0.1

    # Numba
    try:
        if __import__('sys').implementation.name == "pypy":
            raise ImportError
        from numba import njit
    except ImportError:
        def njit(func):
            return func

cv2.setUseOptimized(True)
cv2.setNumThreads(4)
