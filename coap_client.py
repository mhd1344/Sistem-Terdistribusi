import asyncio
import json
import sys
import time
from aiocoap import Context, Message, GET, POST

COAP_URI = "coap://127.0.0.1:5683/data"

async def verify_get():
    protocol = await Context.create_client_context()
    request = Message(code=GET, uri=COAP_URI)
    response = await protocol.request(request).response
    recv_ts = time.time()

    raw = response.payload.decode("utf-8")
    data = json.loads(raw)
    e2e_delay = recv_ts - data.get("sent_ts", recv_ts)
    print(f"[CoAP GET Client] Data diterima dari CoAP Server:")
    print(f"  ID      : {data.get('id')}")
    print(f"  Source  : {data.get('source')}")
    print(f"  Payload : {data.get('payload')}")
    print(f"  E2E Delay: {e2e_delay:.4f} detik")

async def send_post(seq=1):
    protocol = await Context.create_client_context()
    pesan = {
        "id": f"coap-{seq:03d}",
        "sequence": seq,
        "sent_ts": time.time(),
        "source": "coap",
        "payload": f"Halo dari CoAP pesan ke-{seq}!"
    }
    payload_bytes = json.dumps(pesan).encode("utf-8")
    request = Message(code=POST, payload=payload_bytes, uri=COAP_URI)
    response = await protocol.request(request).response
    print(f"[CoAP POST Client] Mengirim ID={pesan['id']} | Status Server: {response.code}")

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "get"
    if mode == "get":
        asyncio.run(verify_get())
    elif mode == "post":
        asyncio.run(send_post(1))