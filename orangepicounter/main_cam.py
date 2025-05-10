from datetime import timezone, datetime
import cv2
import time
import logging
import argparse

from orangepicounter.config import Config
from orangepicounter.counter.counting import run
from orangepicounter.database.local_db import get_pause, set_heartbeat_camera, set_visualize_file

logger = logging.getLogger(__name__)

class CCTVStreamer:
    def __init__(self, camera_ip, camera_mac):
        self.camera_ip = camera_ip
        # Use MAC address without colons as identifier
        self.camera_name = camera_mac.replace(':', '').upper()
        self.rtsp_urls = [
            f"rtsp://samsam:samsam@{camera_ip}:{Config.RTSP_PORT}/stream2",
            f"rtsp://samsam:samsam@{camera_ip}:{Config.RTSP_PORT}/stream1",
        ]

        # attributes that will be modified
        self.cap = None
        self.current_url_index = 0

    def connect(self) -> bool:
        """Try connecting with different RTSP URLs"""
        while self.current_url_index < len(self.rtsp_urls):
            url = self.rtsp_urls[self.current_url_index]
            print(f"{datetime.now(timezone.utc).isoformat()} - Trying: {url}")
            try:
                self.cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, Config.CAP_BUFFER_SIZE)
                self.cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, Config.CONNECTION_TIMEOUT * 1000)
                self.cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, Config.FRAME_TIMEOUT * 1000)
                try:
                    self.cap.set(cv2.CAP_PROP_HW_ACCELERATION, cv2.VIDEO_ACCELERATION_ANY)
                except Exception as err:
                    print("connect to videocapture - set HW_Acceleration issue: ", err)
                if self.cap.isOpened():
                    print(f"{datetime.now(timezone.utc).isoformat()} - Connected: {url}")
                    return True
            except Exception as err:
                print("connect to videocapture issue: ", err)
            self.current_url_index += 1
        return False

    def reconnect(self) -> bool:
        """Close existing connection and try to reconnect"""
        if self.cap:
            self.cap.release()
            time.sleep(1)
        self.current_url_index = 0
        return self.connect()

    def process_stream(self):
        """Main stream processing loop"""
        while True:
            self.cap = None
            self.current_url_index = 0

            #
            # set_visualize_file(
            #     self.camera_name,
            #     True
            # )

            if get_pause(self.camera_name):
                time.sleep(1)
            else:
                if not self.connect():
                    print("Exiting after failure gracefully…")
                    # time.sleep(Config.RETRY_DELAY)
                    break

                try:
                    # Call run() directly in the same process
                    run(self.cap, self.camera_name)
                except Exception as e:
                    logger.error(f"Error during counting: {e}")
                finally:
                    # After run() stopped, apply MOVING_DELAY
                    if get_pause(self.camera_name):
                        time.sleep(1)
                    else:
                        print("*Run ended; applying MOVING_DELAY*")
                        time.sleep(Config.MOVING_DELAY)

                # Cleanup
                if self.cap:
                    self.cap.release()
                    cv2.destroyAllWindows()
                    self.cap = None


def start_streamer(camera_ip, camera_mac):
    streamer = CCTVStreamer(camera_ip=camera_ip, camera_mac=camera_mac)
    streamer.process_stream()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start a CCTV streamer for a single camera.")
    parser.add_argument("--ip", required=True, help="IP address of the camera")
    parser.add_argument("--mac", required=True, help="MAC address of the camera (colons allowed)")
    args = parser.parse_args()

    # Configure logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    start_streamer(camera_ip=args.ip, camera_mac=args.mac)
