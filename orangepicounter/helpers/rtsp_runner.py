import cv2
import time

# Function to check RTSP stream quality
def check_rtsp_stream(rtsp_url, num_frames_to_check=100):
    # Open the RTSP stream
    cap = cv2.VideoCapture(rtsp_url)

    if not cap.isOpened():
        print(f"Error: Unable to open RTSP stream at {rtsp_url}")
        return

    # Get the resolution of the stream
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Stream Resolution: {width}x{height}")

    # Initialize variables for FPS calculation
    start_time = time.time()
    frame_count = 0

    # Read frames from the stream
    while frame_count < num_frames_to_check:
        ret, frame = cap.read()
        if not ret:
            print("Error: Failed to read frame from stream.")
            break

        frame_count += 1

        # Optional: Display the frame (for debugging)
        cv2.imshow('RTSP Stream', frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    # Calculate FPS
    end_time = time.time()
    elapsed_time = end_time - start_time
    fps = frame_count / elapsed_time
    print(f"FPS: {fps:.2f}")

    # Release resources
    cap.release()
    cv2.destroyAllWindows()
