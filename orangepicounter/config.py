import cv2

class Config:
    # Fixed frame dimensions
    FRAME_SIZE = (80, 46)

    INITIAL_SKIP_FRAMES = 2
    FRAME_COUNTER_MAX = 10_000

    # Background subtraction parameters
    BACKGROUND_HISTORY = 150
    BACKGROUND_VAR_THRESHOLD = 32
    BACKGROUND_DETECT_SHADOWS = False
    BACKGROUND_LEARNING_RATE = -1

    # noise reduction parameters
    # FASTNL_MEANS_DENOISING_H = 14  # Slightly stronger denoising for low-light (12-16)
    # FASTNL_MEANS_DENOISING_TEMPLATE_WINDOW_SIZE = 7  # Preserve edges while removing noise
    # FASTNL_MEANS_DENOISING_SEARCH_WINDOW_SIZE = 11  # Reduced to avoid blending motion-blurred regions

    # CLAHE_CLIP_LIMIT = 5.0
    # CLAHE_TILE_GRID_SIZE = 8

    # Initial change
    AVG_V_INIT_TARGET_BORDER = 0.6
    INITIAL_VELOCITY_FACTOR = 0.25  # how fast to go to the center
    INITIAL_DSIZE_FROM_UP = (0.3, 0.3)
    INITIAL_DSIZE_FROM_DOWN = (-0.3, -0.3)

    CONTOUR_DIVISION_THRESHOLD = 64

    # Image processing parameters
    GAUSSIAN_BLUR_KERNEL_SIZE = 3
    # GAUSSIAN_BLUR_STD = 3
    # DILATION_ITERATIONS = 1
    # EROSION_ITERATIONS = 1
    FRAME_EXTENSION_RATIO = 1./6.

    # Bbox line detection parameters
    # LINE_ANGLE_STEP = 30  # Degrees
    # LINE_SHIFT_STEP_RATIO = 0.25  # Width-based ratio

    # Object detection thresholds (area ratios)
    MIN_CONTOUR_AREA_ORI = 2
    # MAX_CONTOUR_WIDTH_RATIO = 0.9
    # MAX_CONTOUR_HEIGHT_RATIO = 0.9

    # Tracking settings
    MAX_TRACK_COST = 2.0
    MAX_COUNTDOWN = 2
    MIN_TRACK_LENGTH = 2

    # Insect detection
    # INSECT_MAX_STD = 1.0
    # INSECT_HAPPENS_RATIO = 0.4
    # INSECT_HAPPENS_MIN_FRAMES = 2 * 15  # 2 seconds at 15 fps

    # Counting parameters (position ratios)
    BORDER_PROXIMITY_BOTTOM_RATIO = 0.2   # Height-based
    BORDER_PROXIMITY_BOTTOM_FLAT_POWER = 4
    
    # these two have to be higher than the border_proximity_bottom_ratio
    DIRECTION_THRESHOLD_RATIO_EXIT = BORDER_PROXIMITY_BOTTOM_RATIO       # the distance difference to allow counting
    DIRECTION_THRESHOLD_RATIO_ENTRY = BORDER_PROXIMITY_BOTTOM_RATIO       # the distance difference to allow counting

    # Counting - Tolerances
    EXTREME_TOL = 0.0
    SYNC_LOCAL_DATABASE_INTERVAL = 1  # seconds

    MAX_HEARTBEAT_DELAY = 2.0  # seconds

    # Visualization
    RECTANGLE_COLORS = {
        'current': (0, 255, 0),
        'tracked': (0, 0, 255)
    }
    VISUALIZE_FRAME_SIZE = (640, 360)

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
