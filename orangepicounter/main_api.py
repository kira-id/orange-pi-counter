import json
import time
import argparse
from datetime import timezone, datetime
from typing import Dict, List
import paho.mqtt.client as paho

from orangepicounter.utils import MetricType
from orangepicounter.database.local_db import (
    get_heartbeat_camera,
    init_tables,
    get_counts,
    set_heartbeat_camera,
    set_pause,
    get_pause,
    get_movement,
    get_suspicious,
    set_shouldvisualize,
    get_shouldvisualize,
    get_debugframe,
)
from orangepicounter.config import Config

# Load MQTT configuration
BROKER = Config.BROKER_HOST
PORT = Config.BROKER_PORT
USERNAME = Config.USERNAME
PASSWORD = Config.PASSWORD
KEEPALIVE = Config.KEEPALIVE

# Topic patterns
# Request:    camera/{camera_id}/{metric}/request
# Response:   camera/{camera_id}/{metric}/response
# Error:      camera/{camera_id}/{metric}/error
# Pause cmd:  camera/{camera_id}/pause
# Pause ack:  camera/{camera_id}/pause/ack
# Get Pause request: camera/{camera_id}/get_pause/request
# Get Pause response: camera/{camera_id}/get_pause/response
# Get Pause error: camera/{camera_id}/get_pause/error
# Get Cameraalive request: camera/{camera_id}/get_camera_alive/request
# Get Cameraalive response: camera/{camera_id}/get_camera_alive/response
# Get Cameraalive error: camera/{camera_id}/get_camera_alive/error
# Movement:   camera/{camera_id}/movement
# Suspicious: camera/{camera_id}/suspicious
# ShouldVisualize cmd: camera/{camera_id}/visualize
# Visualize ack: camera/{camera_id}/visualize/ack
# Visualization frame: camera/{camera_id}/visualization

def _get_metric_counts(
    camera_id: str,
    metric: MetricType,
    division: str,
    start_time: datetime,
    end_time: datetime,
) -> List[Dict]:
    init_tables(camera_id)
    return get_counts(camera_id, metric, division, start_time, end_time)


def on_connect(client, userdata, flags, rc, properties=None):
    print(f"INFO: Connected with result code {rc}")
    camera_id = userdata['camera_id']
    # Subscribe with qos=0 for reliable delivery
    client.subscribe(f"camera/{camera_id}/+/request", qos=0)
    client.subscribe(f"camera/{camera_id}/pause", qos=0)
    client.subscribe(f"camera/{camera_id}/visualize", qos=0)


def on_message(client, userdata, msg):
    topic_parts = msg.topic.split('/')
    if len(topic_parts) < 3:
        return

    camera_id = userdata['camera_id']
    action = topic_parts[2]

    if action == 'pause':
        try:
            payload = json.loads(msg.payload)
            value = bool(payload.get('value', False))
            set_pause(camera_id, value)
            ack_topic = f"camera/{camera_id}/pause/ack"
            client.publish(ack_topic, json.dumps({"message": f"Pause set to {value}"}), qos=0)
        except Exception as e:
            print(f"ERROR: Invalid pause payload: {e}")
        return

    if action == 'visualize':
        try:
            payload = json.loads(msg.payload)
            value = bool(payload.get('value', False))
            set_shouldvisualize(camera_id, value)
            ack_topic = f"camera/{camera_id}/visualize/ack"
            client.publish(ack_topic, json.dumps({"message": f"Visualize set to {value}"}), qos=0)
        except Exception as e:
            print(f"ERROR: Invalid visualize payload: {e}")
        return

    # Handle get_pause request
    if action == 'get_pause':
        if len(topic_parts) < 4 or topic_parts[3] != 'request':
            print(f"WARNING: Unexpected get_pause topic structure: {msg.topic}")
            return
        try:
            data = json.loads(msg.payload)
            current_pause = get_pause(camera_id)
            resp_topic = f"camera/{camera_id}/get_pause/response"
            client.publish(resp_topic, json.dumps({
                "paused": current_pause,
                "correlation": data.get('correlation'),
            }), qos=0)
        except Exception as e:
            print(f"ERROR: Pause error: {e}")
            err_topic = f"camera/{camera_id}/get_pause/error"
            client.publish(err_topic, json.dumps({
                "error": str(e),
                "correlation": data.get('correlation', None),
            }), qos=0)
        return

    # Handle get_cameraalive request
    if action == 'get_cameraalive':
        if len(topic_parts) < 4 or topic_parts[3] != 'request':
            print(f"WARNING: Unexpected get_cameraalive topic structure: {msg.topic}")
            return
        try:
            set_heartbeat_camera(camera_id, False)  # reset to False for check
            time.sleep(Config.SYNC_LOCAL_DATABASE_INTERVAL * 1.05)
            data = json.loads(msg.payload)
            current_heartbeat = get_heartbeat_camera(camera_id)
            resp_topic = f"camera/{camera_id}/get_cameraalive/response"
            client.publish(resp_topic, json.dumps({
                "cameraalive": current_heartbeat,
                "correlation": data.get('correlation'),
            }), qos=0)
        except Exception as e:
            print(f"ERROR: Pause error: {e}")
            err_topic = f"camera/{camera_id}/get_cameraalive/error"
            client.publish(err_topic, json.dumps({
                "error": str(e),
                "correlation": data.get('correlation', None),
            }), qos=0)
        return

    # Metric request
    if action.lower() in [m.value for m in MetricType]:
        try:
            data = json.loads(msg.payload)
            division = "second"  # hardcoded for now
            start_time = datetime.fromisoformat(data['start_time'])
            end_time = datetime.fromisoformat(data['end_time'])
            metric = MetricType(action.lower())
            counts = _get_metric_counts(camera_id, metric, division, start_time, end_time)
            resp_topic = f"camera/{camera_id}/{action}/response"
            client.publish(resp_topic, json.dumps({
                "data": counts,
                "correlation": data.get('correlation'),
            }, default=str), qos=0)
        except Exception as e:
            print(f"ERROR: Metric request error: {e}")
            err_topic = f"camera/{camera_id}/{action}/error"
            client.publish(err_topic, json.dumps({"error": str(e), "correlation": data.get('correlation'),}), qos=0)
    else:
        print(f"WARNING: Unknown action: {action}")


def publish_events_loop(client, camera_id: str,
                        movement_interval: float = 1.0,
                        viz_interval: float = 0.2):
    """
    Loop to check movement, suspicious, and visualization flags and publish events.
    - movement and suspicious checks run every `movement_interval` seconds (default 1s)
    - visualization runs every `viz_interval` seconds (default 0.2s)
    """
    last_move_time = time.time()
    last_susp_time = time.time()
    last_viz_time = time.time()
    # determine sleep interval to be the smaller of the two
    sleep_interval = min(movement_interval, viz_interval)

    while True:
        now = time.time()
        try:
            # check movement
            if now - last_move_time >= movement_interval:
                if get_movement(camera_id):
                    topic = f"camera/{camera_id}/movement"
                    client.publish(
                        topic,
                        json.dumps({"timestamp": datetime.now(timezone.utc).isoformat()}),
                        qos=0
                    )
                last_move_time = now

            # check suspicious
            if now - last_susp_time >= movement_interval:
                if get_suspicious(camera_id):
                    topic = f"camera/{camera_id}/suspicious"
                    client.publish(
                        topic,
                        json.dumps({"timestamp": datetime.now(timezone.utc).isoformat()}),
                        qos=0
                    )
                last_susp_time = now

            # check visualization
            if get_shouldvisualize(camera_id) and (now - last_viz_time) >= viz_interval:
                frame_rec = get_debugframe(camera_id)
                if frame_rec:
                    _, b64_frame = frame_rec
                    viz_topic = f"camera/{camera_id}/visualization"
                    payload = {"frame": b64_frame}
                    client.publish(viz_topic, json.dumps(payload), qos=0)
                last_viz_time = now

        except Exception as e:
            print(f"ERROR: Error in event loop for camera {camera_id}: {e}")

        time.sleep(sleep_interval)


def parse_args():
    parser = argparse.ArgumentParser(description="MQTT camera service for movement and metrics")
    parser.add_argument(
        '--camera-id', '-c',
        required=True,
        help='Unique camera identifier'
    )
    parser.add_argument(
        '--viz-interval', '-v',
        type=float,
        default=0.2,
        help='Interval in seconds between visualization publishes'
    )
    parser.add_argument(
        '--movement-interval', '-m',
        type=float,
        default=1.0,
        help='Interval in seconds between movement publishes'
    )
    return parser.parse_args()


def main():
    args = parse_args()
    camera_id = args.camera_id.replace(':', '').upper()  # clean the id
    viz_interval = args.viz_interval
    movement_interval = args.movement_interval

    client = paho.Client(client_id=camera_id, userdata={'camera_id': camera_id}, protocol=paho.MQTTv5)
    client.on_connect = on_connect

    # Enable TLS
    client.tls_set(tls_version=paho.ssl.PROTOCOL_TLS)
    client.username_pw_set(USERNAME, PASSWORD)
    client.connect(BROKER, PORT, KEEPALIVE)

    client.on_message = on_message

    # Start background loop for events
    client.loop_start()
    try:
        publish_events_loop(client, camera_id, movement_interval= movement_interval, viz_interval=viz_interval)
    except KeyboardInterrupt:
        print("INFO: Shutting down...")
    finally:
        client.loop_stop()
        client.disconnect()

if __name__ == '__main__':
    main()
