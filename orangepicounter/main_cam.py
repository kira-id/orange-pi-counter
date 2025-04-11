import cv2
import time
import multiprocessing
import logging
import sys

from orangepicounter.config import Config
from orangepicounter.helpers.router_devices import get_devices
from orangepicounter.counter.counting import run


logger = logging.getLogger(__name__)


class CCTVStreamer:
    def __init__(self, camera_ip, camera_name):
        self.camera_ip = camera_ip
        self.camera_name = camera_name
        self.cap = None
        self.rtsp_urls = [
            f"rtsp://samsam:samsam@{camera_ip}:{Config.RTSP_PORT}/stream2",
            f"rtsp://samsam:samsam@{camera_ip}:{Config.RTSP_PORT}/stream1",
        ]
        self.current_url_index = 0

    def connect(self):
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
                except:
                    pass

                if self.cap.isOpened():
                    print(f"Connected: {url}")
                    return True

            except:
                pass

            self.current_url_index += 1

        return False

    def reconnect(self):
        """Close existing connection and try to reconnect"""
        if self.cap:
            self.cap.release()
            time.sleep(1)
        self.current_url_index = 0
        return self.connect()

    def process_stream(self):
        """Main stream processing loop"""
        while True:
            if not self.connect():
                print("Retrying after failure...")
                time.sleep(Config.RETRY_DELAY)
                continue
            loop_delay = Config.RETRY_DELAY

            try:
                status = run(self.cap, self.camera_name)

                if status is not None:
                    loop_delay = Config.MOVING_DELAY
                    print("*Pausing as there is a movement/suspicion*")
            
            except KeyboardInterrupt:
                print("Interrupted")
                break
            except:
                pass
            finally:
                if self.cap:
                    self.cap.release()
                    cv2.destroyAllWindows()

            time.sleep(loop_delay)

def start_streamer(device_ip, device_name):
    streamer = CCTVStreamer(camera_ip=device_ip, camera_name=device_name)
    streamer.process_stream()


def main():
    devices = get_devices()
    processes = []

    # 1) spawn one Process per device, targeting our wrapper
    for device_info in devices:
        p = multiprocessing.Process(
            target=start_streamer,
            args=device_info,
            daemon=False
        )
        p.start()
        processes.append(p)

    # 2) wait for them, but as soon as one fails, shut everything down
    exit_code = 0
    for p in processes:
        p.join()
        if p.exitcode != 0:
            exit_code = p.exitcode
            logger.error("Process %r exited with code %d; terminating others.", p, p.exitcode)
            break

    # 3) if any child failed, kill any still‑running ones
    if exit_code != 0:
        for p in processes:
            if p.is_alive():
                p.terminate()
        # propagate failure
        sys.exit(exit_code)

    # otherwise all succeeded
    logger.info("All streamers completed successfully.")


if __name__ == "__main__":
    main()
