import cv2

class Config:
    # Fixed frame dimensions
    FRAME_SIZE = (160, 90)
    INITIAL_SKIP_FRAMES = 10

    # Background subtraction parameters
    BACKGROUND_HISTORY = 600
    BACKGROUND_VAR_THRESHOLD = 80
    BACKGROUND_DETECT_SHADOWS = False

    # Image processing parameters
    GAUSSIAN_BLUR_KERNEL_SIZE = 5
    GAUSSIAN_BLUR_STD = 5
    DILATION_ITERATIONS = 1
    FRAME_EXTENSION_RATIO = 1.0/6.0

    # Bbox line detection parameters
    LINE_ANGLE_STEP = 30  # Degrees
    LINE_SHIFT_STEP_RATIO = 0.1  # Width-based ratio

    # Object detection thresholds (area ratios)
    MIN_CONTOUR_AREA_RATIO = 0.005
    MAX_CONTOUR_WIDTH_RATIO = 0.8
    MAX_CONTOUR_HEIGHT_RATIO = 0.8

    # Tracking settings
    MAX_TRACK_COST = 4.0
    MAX_COUNTDOWN = 1
    MIN_TRACK_LENGTH = 3

    # Counting parameters (position ratios)
    BORDER_PROXIMITY_BOTTOM_RATIO = 0.1   # Height-based
    BORDER_PROXIMITY_TOP_RATIO = 0.3      # Height-based
    DIRECTION_THRESHOLD_RATIO = 0.1       # Height-based
    VISUALIZE_COUNTER_POSITION = (10, 30) # (Width, Height)

    # Visualization
    VISUALIZE = False
    RECTANGLE_COLORS = {
        'current': (0, 255, 0),
        'tracked': (0, 0, 255)
    }
    VISUALIZE_FRAME_SIZE = (640, 360)

    # Motion detection
    MOVEMENT_RATIO_THRESHOLD = 0.8

    # Human detection
    SUSPICIOUS_SPEED_THRESHOLD_RATIO = 0.01
    SUSPICIOUS_SPEED_EVAL_FRAMES = 30

    # Tolerances
    EXTREME_TOL = 0.03
    SIZE_TOL = 0.3

    # Main loop
    RTSP_PORT = 554
    CONNECTION_TIMEOUT = 10  # seconds
    FRAME_TIMEOUT = 5  # seconds
    RETRY_DELAY = 5  # seconds
    CAP_BUFFER_SIZE = 100

    # Database Configuration
    DATABASE_URL = "mysql+pymysql://samuelkk:samuelkk_2025@localhost/matawalet"
    FIREBASE_PROJECT_ID = "matawalet"
    SYNC_INTERVAL = 60  # seconds
    TIME_UNITS = ["second", "minute", "hour", "day", "month"]
    SYNC_LOCAL_DATABASE_INTERVAL = 1  # seconds

    MOVING_DELAY = 60  # seconds

    ROOT_DIRECTORY = "/usr/local/cekloksmk"
    ROOT_TEMP_DIRECTORY = "/dev/shm"

    SD_CARD_TOTAL_STORAGE_THRESHOLD = 0.9

    # For MQTT
    BROKER_HOST = "97bb95f064eb46829b3cd883bfce8061.s1.eu.hivemq.cloud"
    BROKER_PORT = 8883
    USERNAME = "samsam"
    PASSWORD = REDACTED_SECRET_0
    KEEPALIVE = 60

# Optimize OpenCV performance
cv2.setUseOptimized(True)
cv2.setNumThreads(4)
