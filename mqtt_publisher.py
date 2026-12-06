import json
import time
import paho.mqtt.client as mqtt

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect("127.0.0.1", 1883, 60)

pesan = {
    "id": "mqtt-001",
    "sequence": 1,
    "sent_ts": time.time(),
    "source": "mqtt",
    "payload": "Halo dari MQTT!"
}

client.publish("iot/mqtt_to_coap", json.dumps(pesan))
print("Pesan terkirim dari MQTT Publisher!")
client.disconnect()