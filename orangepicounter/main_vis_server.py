import argparse
from datetime import datetime
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import cv2
import numpy as np  # Added import for creating error frames
from orangepicounter.database.local_db import get_debugframe
from orangepicounter.helpers.image import deserialize

class StreamingHandler(BaseHTTPRequestHandler):
    def __init__(self, camera_id, *args, **kwargs):
        self.camera_id = camera_id
        self.last_timestamp = None
        super().__init__(*args, **kwargs)

    def _set_cors_headers(self):
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        self.send_response(204)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == '/stream':
            print(f"Client connected to stream for camera {self.camera_id}")  # Print on client request
            self.send_response(200)
            self._set_cors_headers()
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()
            
            try:
                while True:
                    frame_data = get_debugframe(self.camera_id)
                    
                    if not frame_data:
                        # Generate error frame
                        frame = np.zeros((90, 160, 3), dtype=np.uint8)
                        cv2.putText(frame, "Frame not found", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
                        cv2.putText(frame, datetime.now().isoformat(), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
                        ret, jpeg = cv2.imencode('.jpg', frame)
                        if ret:
                            self.wfile.write(b'--frame\r\n')
                            self.send_header('Content-Type', 'image/jpeg')
                            self.send_header('Content-Length', len(jpeg))
                            self._set_cors_headers()
                            self.end_headers()
                            self.wfile.write(jpeg.tobytes())
                            self.last_timestamp = time.time()  # Update timestamp to prevent caching
                        time.sleep(0.033)  # Maintain frame rate
                        continue
                        
                    timestamp, b64_str = frame_data
                    
                    if timestamp != self.last_timestamp:
                        frame = deserialize(b64_str)
                        ret, jpeg = cv2.imencode('.jpg', frame)
                        
                        if ret:
                            self.wfile.write(b'--frame\r\n')
                            self.send_header('Content-Type', 'image/jpeg')
                            self.send_header('Content-Length', len(jpeg))
                            self._set_cors_headers()
                            self.end_headers()
                            self.wfile.write(jpeg.tobytes())
                            self.last_timestamp = timestamp
                            
                    time.sleep(0.033)  # ~30 FPS
            except Exception as e:
                print(f"Stream closed: {e}")

class StreamingServer(HTTPServer):
    def __init__(self, camera_id, port, handler_class=StreamingHandler):
        self.camera_id = camera_id
        super().__init__(('', port), lambda *args: handler_class(camera_id, *args))

def main():
    parser = argparse.ArgumentParser(description='Camera streaming server')
    parser.add_argument('--camera-id', '-c', required=True, help='Camera identifier')
    parser.add_argument('--port', '-p', type=int, default=8080, help='Streaming port (default: 8080)')
    args = parser.parse_args()

    print(f"Starting streaming server for camera {args.camera_id} on port {args.port}")
    
    camera_id = args.camera_id.replace(':', '').upper()
    server = StreamingServer(camera_id, args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
