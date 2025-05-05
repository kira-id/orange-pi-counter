import cv2

class Config:
    # Fixed frame dimensions
    FRAME_SIZE = (160, 90)

    INITIAL_SKIP_FRAMES = 5
    FRAME_COUNTER_MAX = 10_000

    # Background subtraction parameters
    BACKGROUND_HISTORY = 3  # for 15 fps
    BACKGROUND_VAR_THRESHOLD = 5
    BACKGROUND_LEARNING_RATE = 0.1
    BACKGROUND_DETECT_SHADOWS = False

    # Image processing parameters
    GAUSSIAN_BLUR_KERNEL_SIZE = 3
    GAUSSIAN_BLUR_STD = 3
    DILATION_ITERATIONS = 1
    EROSION_ITERATIONS = 1
    FRAME_EXTENSION_RATIO = 1.0/6.0

    # Bbox line detection parameters
    LINE_ANGLE_STEP = 30  # Degrees
    LINE_SHIFT_STEP_RATIO = 0.25  # Width-based ratio

    # Object detection thresholds (area ratios)
    MIN_CONTOUR_AREA_RATIO = 0.001
    # MAX_CONTOUR_WIDTH_RATIO = 0.9
    # MAX_CONTOUR_HEIGHT_RATIO = 0.9

    # Tracking settings
    MAX_TRACK_COST = 5.0
    MAX_COUNTDOWN = 2
    MIN_TRACK_LENGTH = 2

    # Insect detection
    INSECT_MAX_STD = 1.0
    INSECT_HAPPENS_RATIO = 0.4
    INSECT_HAPPENS_MIN_FRAMES = 2 * 15  # 2 seconds at 15 fps

    # Counting parameters (position ratios)
    BORDER_PROXIMITY_BOTTOM_RATIO = 0.1   # Height-based
    DIRECTION_THRESHOLD_RATIO = 0.2       # the distance difference to allow counting
    # Counting - Tolerances
    EXTREME_TOL = 0.03
    SYNC_LOCAL_DATABASE_INTERVAL = 1  # seconds

    MAX_HEARTBEAT_DELAY = 2.0  # seconds

    # Visualization
    RECTANGLE_COLORS = {
        'current': (0, 255, 0),
        'tracked': (0, 0, 255)
    }
    VISUALIZE_FRAME_SIZE = (160, 90)

    # Motion detection
    MOVEMENT_RATIO_THRESHOLD = 0.8

    # Human detection
    SUSPICIOUS_SPEED_THRESHOLD_RATIO = 0.1
    SUSPICIOUS_SPEED_EVAL_FRAMES = 3 * 15  # 8 seconds * 15 fps
    
    # Main loop
    RTSP_PORT = 554
    CONNECTION_TIMEOUT = 10  # seconds
    FRAME_TIMEOUT = 5  # seconds
    # RETRY_DELAY = 5  # seconds
    CAP_BUFFER_SIZE = 100

    # Database Configuration
    DATABASE_URL = "mysql+pymysql://samuelkk:samuelkk_2025@localhost/matawalet"
    FIREBASE_PROJECT_ID = "matawalet"
    SYNC_INTERVAL = 60  # seconds

    MOVING_DELAY = 120  # seconds

    ROOT_DIRECTORY = "/usr/local/cekloksmk"
    ROOT_TEMP_DIRECTORY = "/dev/shm"

    SD_CARD_TOTAL_STORAGE_THRESHOLD = 0.9

    # For MQTT
    BROKER_HOST = "97bb95f064eb46829b3cd883bfce8061.s1.eu.hivemq.cloud"
    BROKER_PORT = 8883
    USERNAME = "samsam"
    PASSWORD = REDACTED_SECRET_0
    KEEPALIVE = 60

    EPSILON = 1e-6

# Optimize OpenCV performance
cv2.setUseOptimized(True)
cv2.setNumThreads(4)
