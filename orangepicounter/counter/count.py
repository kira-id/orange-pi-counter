import systemd.daemon
import socket
import cv2
from pathlib import Path
import time
from datetime import datetime

# Constants
RTSP_PORT = 554
CONNECTION_TIMEOUT = 10  # seconds
FRAME_TIMEOUT = 5  # seconds
RETRY_DELAY = 5  # seconds
RES_WIDTH = 640
RES_HEIGHT = 360
CAP_BUFFER_SIZE = 10

class CCTVStreamer:
    def __init__(self, camera_ip):
        self.camera_ip = camera_ip
        self.cap = None
        self.rtsp_urls = [
            f"rtsp://samsam:samsam@{camera_ip}:{RTSP_PORT}/stream2",
            f"rtsp://samsam:samsam@{camera_ip}:{RTSP_PORT}/stream1",
        ]
        self.current_url_index = 0

    def connect(self):
        """Try connecting with different RTSP URLs"""
        while self.current_url_index < len(self.rtsp_urls):
            url = self.rtsp_urls[self.current_url_index]
            print(f"Trying: {url}")
            try:
                self.cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
                print(self.cap.get(cv2.CAP_PROP_BUFFERSIZE))
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, CAP_BUFFER_SIZE)
                self.cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, CONNECTION_TIMEOUT * 1000)
                self.cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, FRAME_TIMEOUT * 1000)
                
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
                time.sleep(RETRY_DELAY)
                continue

            try:
                while True:
                    start_time = time.time()
                    ret, frame = self.cap.read()
                    if not ret:
                        print("Failed to read frame")
                        break

                    frame = cv2.resize(frame, (RES_WIDTH, RES_HEIGHT))
                    print(f"Frame OK ({time.time() - start_time:.2f}s)")
                    
                    
                    # cv2.imshow("asdf", frame)
                    # cv2.waitKey(1)
                    


                    # You can save or process the frame here
                    # For demo:
                    # print(frame)

            except KeyboardInterrupt:
                print("Interrupted")
                break
            except:
                pass
            finally:
                if self.cap:
                    self.cap.release()

            time.sleep(RETRY_DELAY)

def main():
    systemd.daemon.notify('READY=1')
    streamer = CCTVStreamer(camera_ip="192.168.1.198")
    streamer.process_stream()

if __name__ == "__main__":
    main()
