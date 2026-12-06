import asyncio
import os
import aiocoap
import aiocoap.resource as resource

BIND_HOST = os.getenv("COAP_BIND", "0.0.0.0")

class DataResource(resource.Resource):
    def __init__(self):
        super().__init__()
        self.latest_data = b"{}"

    async def render_get(self, request):
        return aiocoap.Message(payload=self.latest_data)

    async def render_post(self, request):
        self.latest_data = request.payload
        return aiocoap.Message(code=aiocoap.CHANGED, payload=b"OK")

async def main():
    root = resource.Site()
    root.add_resource(['data'], DataResource())
    await aiocoap.Context.create_server_context(root, bind=(BIND_HOST, 5683))
    print(f"[CoAP Server] Aktif di coap://{BIND_HOST}:5683/data", flush=True)
    await asyncio.get_running_loop().create_future()

if __name__ == "__main__":
    asyncio.run(main())