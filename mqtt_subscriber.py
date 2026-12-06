import csv
import json
import os
import time
import paho.mqtt.client as mqtt

MQTT_BROKER = os.getenv("MQTT_BROKER", "127.0.0.1")
TOPIC_OUT = "iot/coap_to_mqtt"
os.makedirs("results", exist_ok=True)
E2E_LOG = "results/e2e_coap_to_mqtt.csv"

if not os.path.exists(E2E_LOG):
    with open(E2E_LOG, "w", newline="") as f:
        csv.writer(f).writerow(["id", "sent_ts", "e2e_recv_ts", "e2e_delay"])

def on_message(client, userdata, msg):
    recv_ts = time.time()
    data = json.loads(msg.payload.decode("utf-8"))
    sent_ts = data.get("sent_ts", recv_ts)
    with open(E2E_LOG, "a", newline="") as f:
        csv.writer(f).writerow([data["id"], sent_ts, recv_ts, recv_ts - sent_ts])

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_message = on_message
client.connect(MQTT_BROKER, 1883, 60)
client.subscribe(TOPIC_OUT)
print("[MQTT Subscriber] Aktif mencatat ke results/e2e_coap_to_mqtt.csv...", flush=True)
client.loop_forever()