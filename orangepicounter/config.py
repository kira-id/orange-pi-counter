import cv2

class Config:
    # Fixed frame dimensions
    FRAME_SIZE = (80, 46)

    INITIAL_SKIP_FRAMES = 5
    FRAME_COUNTER_MAX = 10_000

    # Background subtraction parameters
    BACKGROUND_HISTORY = 150
    BACKGROUND_VAR_THRESHOLD = 16
    BACKGROUND_DETECT_SHADOWS = False
    BACKGROUND_LEARNING_RATE = -1

    # noise reduction parameters
    # FASTNL_MEANS_DENOISING_H = 14  # Slightly stronger denoising for low-light (12-16)
    # FASTNL_MEANS_DENOISING_TEMPLATE_WINDOW_SIZE = 7  # Preserve edges while removing noise
    # FASTNL_MEANS_DENOISING_SEARCH_WINDOW_SIZE = 11  # Reduced to avoid blending motion-blurred regions

    # CLAHE_CLIP_LIMIT = 5.0
    # CLAHE_TILE_GRID_SIZE = 8

    # # ----------------------------
    # # GSOC Background Subtraction 
    # # (Optimized for static cameras, motion blur rejection)
    # # ----------------------------
    # BGS_GSOC_MC = 0                       # No motion compensation (static camera)
    # BGS_GSOC_N_SAMPLES = 35               # More samples = better motion blur handling
    # BGS_GSOC_REPLACE_RATE = 0.0015        # Slower model updates to ignore transient blur
    # BGS_GSOC_PROPAGATION_RATE = 0.003     # Reduced spatial spreading of noise
    # BGS_GSOC_HITS_THRESHOLD = 48          # Stricter foreground validation (ignore blur artifacts)
    
    # # Adaptive threshold adjustments
    # BGS_GSOC_ALPHA = 0.018                # Balanced sensitivity for low-contrast motion
    # BGS_GSOC_BETA = 0.0018                # Optimized for low-light thresholding
    
    # # Blinking suppression
    # BGS_GSOC_BLINK_SUPPRESSION_DECAY = 0.25       # Stronger flicker reduction
    # BGS_GSOC_BLINK_SUPPRESSION_MULTIPLIER = 0.03  # Aggressive false positive suppression
    
    # # Noise removal
    # BGS_GSOC_NOISE_REMOVAL_BG = 0.002     # Aggressive background cleaning
    # BGS_GSOC_NOISE_REMOVAL_FG = 0.0008    # Retain true motion while removing blur artifacts

    # Image processing parameters
    # GAUSSIAN_BLUR_KERNEL_SIZE = 3
    # GAUSSIAN_BLUR_STD = 3
    # DILATION_ITERATIONS = 1
    # EROSION_ITERATIONS = 1
    FRAME_EXTENSION_RATIO = 1./6.

    # Bbox line detection parameters
    # LINE_ANGLE_STEP = 30  # Degrees
    # LINE_SHIFT_STEP_RATIO = 0.25  # Width-based ratio

    # Object detection thresholds (area ratios)
    MIN_CONTOUR_AREA_RATIO = 0.001
    # MAX_CONTOUR_WIDTH_RATIO = 0.9
    # MAX_CONTOUR_HEIGHT_RATIO = 0.9

    # Tracking settings
    MAX_TRACK_COST = 4.0
    MAX_COUNTDOWN = 2
    MIN_TRACK_LENGTH = 2
    INITIAL_VELOCITY_FACTOR = 0.5  # how fast to go to the center

    # Insect detection
    # INSECT_MAX_STD = 1.0
    # INSECT_HAPPENS_RATIO = 0.4
    # INSECT_HAPPENS_MIN_FRAMES = 2 * 15  # 2 seconds at 15 fps

    # Counting parameters (position ratios)
    BORDER_PROXIMITY_BOTTOM_RATIO = 0.15   # Height-based
    BORDER_PROXIMITY_BOTTOM_FLAT_POWER = 4
    DIRECTION_THRESHOLD_RATIO_EXIT = 0.24       # the distance difference to allow counting
    DIRECTION_THRESHOLD_RATIO_ENTRY = 0.24       # the distance difference to allow counting
    # Counting - Tolerances
    EXTREME_TOL = 0.0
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

    MAX_INIT_COUNTS = 1000

# Optimize OpenCV performance
cv2.setUseOptimized(True)
cv2.setNumThreads(4)
