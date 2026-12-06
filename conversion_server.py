import asyncio
import csv
import json
import os
import time
import psutil
import paho.mqtt.client as mqtt
from aiocoap import Context, Message, GET, POST

COAP_URI = os.getenv("COAP_URI", "coap://127.0.0.1:5683/data")
MQTT_BROKER = os.getenv("MQTT_BROKER", "127.0.0.1")
TOPIC_MQTT_TO_COAP = "iot/mqtt_to_coap"
TOPIC_COAP_TO_MQTT = "iot/coap_to_mqtt"

os.makedirs("results", exist_ok=True)
CONV_LOG = "results/conversion_log.csv"
RES_LOG = "results/resource_log.csv"

processed_coap_ids = set()
main_loop = None

def init_csv():
    if not os.path.exists(CONV_LOG):
        with open(CONV_LOG, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "direction", "id", "sent_ts", "recv_ts", "done_ts", "conv_delay"])
    if not os.path.exists(RES_LOG):
        with open(RES_LOG, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "cpu_percent", "memory_mb"])

def log_conversion(direction, msg_id, sent_ts, recv_ts, done_ts):
    with open(CONV_LOG, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([done_ts, direction, msg_id, sent_ts, recv_ts, done_ts, done_ts - recv_ts])

async def monitor_resources():
    proc = psutil.Process(os.getpid())
    proc.cpu_percent(interval=None)
    while True:
        await asyncio.sleep(1.0)
        cpu = proc.cpu_percent(interval=None)
        mem_mb = proc.memory_info().rss / (1024 * 1024)
        with open(RES_LOG, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([time.time(), cpu, round(mem_mb, 2)])

async def forward_mqtt_to_coap(coap_ctx, payload_bytes, data, recv_ts):
    request = Message(code=POST, payload=payload_bytes, uri=COAP_URI)
    await coap_ctx.request(request).response
    done_ts = time.time()
    log_conversion("mqtt_to_coap", data["id"], data.get("sent_ts", recv_ts), recv_ts, done_ts)

async def poll_coap_to_mqtt(mqtt_client, coap_ctx):
    while True:
        await asyncio.sleep(1.0)  # Polling interval 1 detik
        try:
            recv_ts = time.time()
            request = Message(code=GET, uri=COAP_URI)
            response = await coap_ctx.request(request).response
            raw = response.payload.decode("utf-8")
            if not raw or raw == "{}":
                continue

            data = json.loads(raw)
            msg_id = data.get("id")
            if data.get("source") == "coap" and msg_id and msg_id not in processed_coap_ids:
                processed_coap_ids.add(msg_id)
                mqtt_client.publish(TOPIC_COAP_TO_MQTT, json.dumps(data))
                done_ts = time.time()
                log_conversion("coap_to_mqtt", msg_id, data.get("sent_ts", recv_ts), recv_ts, done_ts)
        except Exception as e:
            print(f"[CoAP->MQTT] Polling error: {e}", flush=True)

async def main():
    global main_loop
    init_csv()
    main_loop = asyncio.get_running_loop()
    coap_ctx = await Context.create_client_context()

    def on_mqtt_message(client, userdata, msg):
        recv_ts = time.time()
        try:
            data = json.loads(msg.payload.decode("utf-8"))
            if "id" in data:
                asyncio.run_coroutine_threadsafe(
                    forward_mqtt_to_coap(coap_ctx, msg.payload, data, recv_ts),
                    main_loop
                )
        except Exception as e:
            print(f"[MQTT->CoAP] Error: {e}", flush=True)

    mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    mqtt_client.on_message = on_mqtt_message
    mqtt_client.connect(MQTT_BROKER, 1883, 60)
    mqtt_client.subscribe(TOPIC_MQTT_TO_COAP)
    mqtt_client.loop_start()

    print("[Conversion Server] Dua arah aktif & logging ke results/...", flush=True)
    await asyncio.gather(
        poll_coap_to_mqtt(mqtt_client, coap_ctx),
        monitor_resources()
    )

if __name__ == "__main__":
    asyncio.run(main())