import json
import uuid
from contextlib import contextmanager

import pytest

from src.application.readings.service import DeviceNotFoundError
from src.infrastructure.mqtt.subscriber import MqttBroker, config_topic


class FakeIngest:
    def __init__(self, known):
        self.known, self.recorded = known, []

    def record_translated(self, reading):
        if reading.device_id not in self.known:
            raise DeviceNotFoundError(str(reading.device_id))
        self.recorded.append(reading)


def make_broker(known=()):
    ingest = FakeIngest(set(known))

    @contextmanager
    def scope():
        yield ingest

    return MqttBroker(url="", ingest_scope=scope), ingest


def message(value=0.41, unit="vwc"):
    return json.dumps({"value": value, "unit": unit}).encode()


def test_a_reading_is_translated_and_ingested_with_source_mqtt():
    device = uuid.uuid4()
    broker, ingest = make_broker([device])
    assert broker.handle_message(f"greenhouse/devices/{device}/reading", message()) is True
    assert len(ingest.recorded) == 1
    reading = ingest.recorded[0]
    assert reading.device_id == device and reading.source == "mqtt"
    assert reading.value == pytest.approx(0.41) and reading.unit == "vwc"


def test_an_unknown_device_is_dropped():
    broker, ingest = make_broker([])
    assert broker.handle_message(f"greenhouse/devices/{uuid.uuid4()}/reading", message()) is False
    assert ingest.recorded == []


@pytest.mark.parametrize(
    "topic",
    [
        "greenhouse/devices/not-a-uuid/reading",
        "greenhouse/devices/{id}/config",
        "greenhouse/devices/{id}",
        "other/devices/{id}/reading",
        "greenhouse/devices/{id}/reading/extra",
    ],
)
def test_unexpected_topics_are_dropped(topic):
    device = uuid.uuid4()
    broker, ingest = make_broker([device])
    assert broker.handle_message(topic.replace("{id}", str(device)), message()) is False
    assert ingest.recorded == []


@pytest.mark.parametrize("payload", [b"not json", b"[1, 2]", b"{}", b"{\"value\": \"abc\"}", b"null"])
def test_bad_payloads_are_dropped(payload):
    device = uuid.uuid4()
    broker, ingest = make_broker([device])
    assert broker.handle_message(f"greenhouse/devices/{device}/reading", payload) is False
    assert ingest.recorded == []


def test_without_an_ingest_scope_messages_are_dropped():
    device = uuid.uuid4()
    assert MqttBroker(url="").handle_message(f"greenhouse/devices/{device}/reading", message()) is False


def test_the_broker_does_nothing_when_no_url_is_set(monkeypatch):
    monkeypatch.delenv("MQTT_BROKER_URL", raising=False)
    broker = MqttBroker()
    assert broker.configured is False
    assert broker.start() is False and broker.running is False
    assert broker.publish_config(uuid.uuid4(), 30, True) is False
    broker.stop()  # safe when never started


def test_the_url_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("MQTT_BROKER_URL", " mqtt://mosquitto:1883 ")
    assert MqttBroker().configured is True
    assert MqttBroker().url == "mqtt://mosquitto:1883"


def test_the_config_topic():
    device = uuid.uuid4()
    assert config_topic(device) == f"greenhouse/devices/{device}/config"