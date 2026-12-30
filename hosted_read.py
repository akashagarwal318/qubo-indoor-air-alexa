import asyncio
import json
from pathlib import Path
from qubopy import QuboAuth, QuboClient, QuboMqttListener
from qubopy.devices import QuboAirPurifier

async def read_room(room):
        from session_store import load_auth
        auth = await load_auth()

        async with QuboClient(auth) as client:
                listener = QuboMqttListener(client)
                devices = await listener.seed_state()
                suffix = {"living room": "Q400", "guest room": "Q500"}[room]
                matches = [d for d in devices if isinstance(d, QuboAirPurifier) and d.name.endswith(suffix)]
                if len(matches) != 1: return None
                d = matches[0]
                results = []
                async with listener:
                        await listener.wait_subscribed()
                        def receive(e):
                                if e.device_uuid == d.device_id and str(e.parameters.get("PM25")).isdigit():
                                        results.append(e.parameters.get("PM25"))
                        listener.add_event_listener(receive, service="aqiStatus")
                        await listener.publish_service_command(device_uuid=d.device_id, service="aqiRefresh", command="refresh", unit_uuid=d.unit_id)
                        for _ in range(40):
                                if results:
                                        value = str(results[-1])
                                        if value.isdigit(): return int(value)
                                await asyncio.sleep(0.1)
                        return None

if __name__ == "__main__":
        import sys, time
        start = time.monotonic()
        try: print(asyncio.run(asyncio.wait_for(read_room(sys.argv[1]), 7)))
        except Exception as e: print(type(e).__name__)
        print("seconds:", round(time.monotonic() - start, 2))
