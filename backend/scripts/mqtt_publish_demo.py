"""Publish one reading to the broker:  python scripts/mqtt_publish_demo.py <device_id> [value]"""
import json
import os
import sys
from urllib.parse import urlparse


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python scripts/mqtt_publish_demo.py <device_id> [value]")
        return 2
    device_id = sys.argv[1]
    value = float(sys.argv[2]) if len(sys.argv) > 2 else 0.41
    url = urlparse(os.getenv("MQTT_BROKER_URL", "mqtt://mosquitto:1883"))

    import paho.mqtt.client as mqtt

    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:  # paho-mqtt 1.x
        client = mqtt.Client()
    client.connect(url.hostname or "mosquitto", url.port or 1883)
    client.loop_start()
    info = client.publish(
        f"greenhouse/devices/{device_id}/reading",
        json.dumps({"value": value, "unit": "vwc"}),
        qos=1,
    )
    info.wait_for_publish(timeout=5)
    client.loop_stop()
    client.disconnect()
    print(f"published {value} to greenhouse/devices/{device_id}/reading")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())