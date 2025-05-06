import argparse
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import cv2
from orangepicounter.database.local_db import get_debugframe
from orangepicounter.helpers.image import deserialize

class StreamingHandler(BaseHTTPRequestHandler):
    def __init__(self, camera_id, *args, **kwargs):
        self.camera_id = camera_id
        self.last_timestamp = None
        super().__init__(*args, **kwargs)

    def _set_cors_headers(self):
        # Allow all origins, methods, and headers (customize as needed)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def do_OPTIONS(self):
        # Handle preflight CORS requests
        self.send_response(204)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        if self.path == '/stream':
            self.send_response(200)
            self._set_cors_headers()
            self.send_header('Content-Type', 
                'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()
            
            try:
                while True:
                    frame_data = get_debugframe(self.camera_id)
                    
                    if not frame_data:
                        time.sleep(0.1)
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
    parser.add_argument('--port', type=int, default=8080, 
                       help='Streaming port (default: 8080)')
    args = parser.parse_args()

    print(f"Starting streaming server for camera {args.camera_id} on port {args.port}")
    
    camera_id = args.camera_id.replace(':', '').upper()  # clean the id
    server = StreamingServer(camera_id, args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == '__main__':
    main()
