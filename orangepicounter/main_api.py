import json
import logging
import time
import argparse
from datetime import UTC, datetime
from typing import Dict, List
import paho.mqtt.client as paho
from paho import mqtt

from orangepicounter.utils import MetricType
from orangepicounter.database.local_db import (
    init_tables,
    get_counts,
    set_pause,
    get_movement,
    get_suspicious,
    set_shouldvisualize,
    get_shouldvisualize,
    set_debugframe,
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
    logging.info(f"Connected with result code {rc}")
    camera_id = userdata['camera_id']
    # Subscribe with QoS=1 for reliable delivery
    client.subscribe(f"camera/{camera_id}/+/request", qos=1)
    client.subscribe(f"camera/{camera_id}/pause", qos=1)
    client.subscribe(f"camera/{camera_id}/visualize", qos=1)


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
            client.publish(ack_topic, json.dumps({"message": f"Pause set to {value}"}), qos=1)
        except Exception as e:
            logging.error(f"Invalid pause payload: {e}")
        return

    if action == 'visualize':
        try:
            payload = json.loads(msg.payload)
            value = bool(payload.get('value', False))
            set_shouldvisualize(camera_id, value)
            ack_topic = f"camera/{camera_id}/visualize/ack"
            client.publish(ack_topic, json.dumps({"message": f"Visualize set to {value}"}), qos=1)
        except Exception as e:
            logging.error(f"Invalid visualize payload: {e}")
        return

    # Metric request
    if action.lower() in [m.value for m in MetricType]:
        try:
            data = json.loads(msg.payload)
            division = "second"
            start_time = datetime.fromisoformat(data['start_time'])
            end_time = datetime.fromisoformat(data['end_time'])
            metric = MetricType(action.lower())
            counts = _get_metric_counts(camera_id, metric, division, start_time, end_time)
            resp_topic = f"camera/{camera_id}/{action}/response"
            client.publish(resp_topic, json.dumps(counts, default=str), qos=1)
        except Exception as e:
            err_topic = f"camera/{camera_id}/{action}/error"
            client.publish(err_topic, json.dumps({"error": str(e)}), qos=1)
    else:
        logging.warning(f"Unknown action: {action}")


def publish_events_loop(client, camera_id: str, viz_interval: float):
    """
    Loop every second to check movement, suspicious, and visualization flags,
    and publish events when True.
    Visualization publishes frame at given viz_interval (seconds).
    """
    last_viz_time = time.time()
    while True:
        try:
            now = time.time()
            if get_movement(camera_id):
                topic = f"camera/{camera_id}/movement"
                client.publish(topic, json.dumps({"timestamp": datetime.now(UTC).isoformat()}), qos=1)
                logging.debug("Published movement event")
            if get_suspicious(camera_id):
                topic = f"camera/{camera_id}/suspicious"
                client.publish(topic, json.dumps({"timestamp": datetime.now(UTC).isoformat()}), qos=1)
                logging.debug("Published suspicious event")
            if get_shouldvisualize(camera_id) and (now - last_viz_time) >= viz_interval:
                frame_rec = get_debugframe(camera_id)
                if frame_rec:
                    timestamp, b64_frame = frame_rec
                    viz_topic = f"camera/{camera_id}/visualization"
                    payload = {"timestamp": timestamp, "frame": b64_frame}
                    client.publish(viz_topic, json.dumps(payload), qos=1)
                    logging.debug("Published visualization frame")
                last_viz_time = now
        except Exception as e:
            logging.error(f"Error in event loop for camera {camera_id}: {e}")
        time.sleep(0.1)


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
        default=0.5,
        help='Interval in seconds between visualization publishes'
    )
    return parser.parse_args()


def main():
    args = parse_args()
    camera_id = args.camera_id.replace(':', '')  # clean the id
    viz_interval = args.viz_interval

    logging.basicConfig(level=logging.INFO)
    client = paho.Client(client_id=camera_id, userdata={'camera_id': camera_id}, protocol=paho.MQTTv5)
    client.on_connect = on_connect

    # Enable TLS
    client.tls_set(tls_version=mqtt.client.ssl.PROTOCOL_TLS)
    client.username_pw_set(USERNAME, PASSWORD)
    client.connect(BROKER, PORT, KEEPALIVE)

    client.on_message = on_message

    # Start background loop for events
    client.loop_start()
    try:
        publish_events_loop(client, camera_id, viz_interval)
    except KeyboardInterrupt:
        logging.info("Shutting down...")
    finally:
        client.loop_stop()
        client.disconnect()

if __name__ == '__main__':
    main()
