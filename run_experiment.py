import argparse
import asyncio
import csv
import json
import os
import time
import paho.mqtt.client as mqtt
from aiocoap import Context, Message, GET, POST

os.makedirs("results", exist_ok=True)

async def run_mqtt_to_coap(broker, coap_uri, rate, duration_sec, payload_kb):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(broker, 1883, 60)
    client.loop_start()

    coap_ctx = await Context.create_client_context()
    dummy_payload = "x" * (payload_kb * 1024)
    total_msgs = rate * duration_sec
    interval = 1.0 / rate

    sent_file = f"results/sent_mqtt_to_coap_{rate}msg.csv"
    e2e_file = f"results/e2e_mqtt_to_coap_{rate}msg.csv"

    with open(sent_file, "w", newline="") as f:
        csv.writer(f).writerow(["id", "sent_ts"])
    with open(e2e_file, "w", newline="") as f:
        csv.writer(f).writerow(["id", "sent_ts", "e2e_recv_ts", "e2e_delay"])

    seen_e2e_ids = set()
    print(f"[Eksperimen] Mulai MQTT->CoAP | Rate={rate} msg/s | Durasi={duration_sec}s | Total={total_msgs} pesan")

    for seq in range(1, total_msgs + 1):
        t0 = time.time()
        msg_id = f"m2c-{rate}-{seq:05d}"
        pesan = {
            "id": msg_id,
            "sequence": seq,
            "sent_ts": t0,
            "source": "mqtt",
            "payload": dummy_payload
        }
        client.publish("iot/mqtt_to_coap", json.dumps(pesan), qos=1)
        with open(sent_file, "a", newline="") as f:
            csv.writer(f).writerow([msg_id, t0])

        # Verifikasi CoAP GET Client secara berkala untuk menghitung E2E delay
        try:
            res = await coap_ctx.request(Message(code=GET, uri=coap_uri)).response
            recv_ts = time.time()
            raw = res.payload.decode("utf-8")
            if raw and raw != "{}":
                d = json.loads(raw)
                if d.get("id") not in seen_e2e_ids and str(d.get("id", "")).startswith(f"m2c-{rate}-"):
                    seen_e2e_ids.add(d["id"])
                    with open(e2e_file, "a", newline="") as f:
                        csv.writer(f).writerow([d["id"], d["sent_ts"], recv_ts, recv_ts - d["sent_ts"]])
        except Exception:
            pass

        elapsed = time.time() - t0
        if elapsed < interval:
            await asyncio.sleep(interval - elapsed)

    client.loop_stop()
    print(f"[Selesai] MQTT->CoAP {rate} msg/s selesai.")

async def run_coap_to_mqtt(coap_uri, rate, duration_sec, payload_kb):
    coap_ctx = await Context.create_client_context()
    dummy_payload = "x" * (payload_kb * 1024)
    total_msgs = rate * duration_sec
    interval = 1.0 / rate

    sent_file = f"results/sent_coap_to_mqtt_{rate}msg.csv"
    with open(sent_file, "w", newline="") as f:
        csv.writer(f).writerow(["id", "sent_ts"])

    print(f"[Eksperimen] Mulai CoAP->MQTT | Rate={rate} msg/s | Durasi={duration_sec}s | Total={total_msgs} pesan")

    for seq in range(1, total_msgs + 1):
        t0 = time.time()
        msg_id = f"c2m-{rate}-{seq:05d}"
        pesan = {
            "id": msg_id,
            "sequence": seq,
            "sent_ts": t0,
            "source": "coap",
            "payload": dummy_payload
        }
        try:
            req = Message(code=POST, payload=json.dumps(pesan).encode("utf-8"), uri=coap_uri)
            await coap_ctx.request(req).response
            with open(sent_file, "a", newline="") as f:
                csv.writer(f).writerow([msg_id, t0])
        except Exception as e:
            print(f"POST error pada {msg_id}: {e}")

        elapsed = time.time() - t0
        if elapsed < interval:
            await asyncio.sleep(interval - elapsed)

    print(f"[Selesai] CoAP->MQTT {rate} msg/s selesai.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--direction", choices=["m2c", "c2m"], required=True)
    parser.add_argument("--rate", type=int, choices=[10, 20], required=True)
    parser.add_argument("--duration", type=int, default=600, help="Durasi dalam detik (default 600s = 10 menit)")
    parser.add_argument("--payload-kb", type=int, default=1, help="Ukuran payload dalam KB (maks 200)")
    parser.add_argument("--broker", default="127.0.0.1")
    parser.add_argument("--coap-uri", default="coap://127.0.0.1:5683/data")
    args = parser.parse_args()

    if args.direction == "m2c":
        asyncio.run(run_mqtt_to_coap(args.broker, args.coap_uri, args.rate, args.duration, args.payload_kb))
    else:
        asyncio.run(run_coap_to_mqtt(args.coap_uri, args.rate, args.duration, args.payload_kb))