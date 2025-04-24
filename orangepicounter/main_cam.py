import cv2
import time
import logging
import argparse
import multiprocessing as mp

from orangepicounter.config import Config
from orangepicounter.counter.counting import run
from orangepicounter.database.local_db import get_pause

logger = logging.getLogger(__name__)

class CCTVStreamer:
    def __init__(self, camera_ip, camera_mac):
        self.camera_ip = camera_ip
        # Use MAC address without colons as identifier
        self.camera_name = camera_mac.replace(':', '')
        self.cap = None
        self.rtsp_urls = [
            f"rtsp://samsam:samsam@{camera_ip}:{Config.RTSP_PORT}/stream2",
            f"rtsp://samsam:samsam@{camera_ip}:{Config.RTSP_PORT}/stream1",
        ]
        self.current_url_index = 0
        self.worker: mp.Process = None

    def connect(self) -> bool:
        """Try connecting with different RTSP URLs"""
        while self.current_url_index < len(self.rtsp_urls):
            url = self.rtsp_urls[self.current_url_index]
            print(f"Trying: {url}")
            try:
                self.cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, Config.CAP_BUFFER_SIZE)
                self.cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, Config.CONNECTION_TIMEOUT * 1000)
                self.cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, Config.FRAME_TIMEOUT * 1000)
                try:
                    self.cap.set(cv2.CAP_PROP_HW_ACCELERATION, cv2.VIDEO_ACCELERATION_ANY)
                except Exception:
                    pass
                if self.cap.isOpened():
                    print(f"Connected: {url}")
                    return True
            except Exception:
                pass
            self.current_url_index += 1
        return False

    def reconnect(self) -> bool:
        """Close existing connection and try to reconnect"""
        if self.cap:
            self.cap.release()
            time.sleep(1)
        self.current_url_index = 0
        return self.connect()

    def _run_worker(self):
        # infinite loop inside run(), exitcode unused
        run(self.cap, self.camera_name)

    def process_stream(self):
        """Main stream processing loop"""
        while True:
            # Check pause flag from DB
            if get_pause(self.camera_name):
                print(f"Paused {self.camera_name}. Waiting to resume…")
                time.sleep(1)
                continue

            if not self.connect():
                print("Retrying after failure…")
                time.sleep(Config.RETRY_DELAY)
                continue

            # Launch run() in a separate process
            self.worker = mp.Process(target=self._run_worker)
            self.worker.start()

            # Monitor the worker: if pause flag flips, terminate it
            while self.worker.is_alive():
                if get_pause(self.camera_name):
                    print(f"Pause {self.camera_name} requested; terminating run()…")
                    self.worker.terminate()
                    break
                time.sleep(1)

            # Ensure worker cleanup
            self.worker.join()

            # After run() stopped, decide on delay
            # If DB pause is active, skip movement pause
            if get_pause(self.camera_name):
                # just loop back to top and wait
                continue

            # If cap is None or ended without DB pause, treat as regular
            # We can't inspect exitcode, so always apply MOVING_DELAY after a run
            print("*Run process ended; applying MOVING_DELAY*")
            time.sleep(Config.MOVING_DELAY)

            # Cleanup
            if self.cap:
                self.cap.release()
                cv2.destroyAllWindows()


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
