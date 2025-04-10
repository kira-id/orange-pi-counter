import cv2
import time
import multiprocessing

from orangepicounter.config import Config
from orangepicounter.helpers.router_devices import get_devices
from orangepicounter.counter.main import run
from orangepicounter.database.firestore_sync import FirestoreSync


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

            try:
                run(self.cap, self.camera_name)

            except KeyboardInterrupt:
                print("Interrupted")
                break
            except:
                pass
            finally:
                if self.cap:
                    self.cap.release()
                    cv2.destroyAllWindows()

            time.sleep(Config.RETRY_DELAY)

def start_streamer(device_ip, device_name):
    streamer = CCTVStreamer(camera_ip=device_ip, camera_name=device_name)
    streamer.process_stream()

def start_db_loop():
    sync = FirestoreSync()
    sync.sync_all()

def main():
    devices = get_devices()
    processes = []

    for device_info in devices:
        p = multiprocessing.Process(target=start_streamer, args=device_info)
        p.start()
        processes.append(p)

    p = multiprocessing.Process(target=start_db_loop)
    p.start()
    processes.append(p)

    # Optional: wait for all to finish
    for p in processes:
        p.join()


if __name__ == "__main__":
    main()
