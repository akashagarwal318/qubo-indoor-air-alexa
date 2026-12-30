"""Request fresh PM2.5 telemetry for one or both Qubo air purifiers."""
import asyncio
import logging
from qubopy import QuboClient, QuboMqttListener
from qubopy.devices import QuboAirPurifier

LOG = logging.getLogger(__name__)
SUFFIX = {"living room": "Q400", "guest room": "Q500"}

async def read_rooms(rooms, timeout=6.0):
    rooms = tuple(dict.fromkeys(rooms))
    if not rooms or any(room not in SUFFIX for room in rooms):
        raise ValueError("Unknown purifier room")
    results = dict.fromkeys(rooms)

    async def fetch():
        from session_store import load_auth
        auth = await load_auth()
        async with QuboClient(auth) as client:
            listener = QuboMqttListener(client)
            devices = await listener.seed_state()
            selected = {}
            for room in rooms:
                matches = [d for d in devices if isinstance(d, QuboAirPurifier)
                           and d.name.endswith(SUFFIX[room])]
                if len(matches) == 1:
                    selected[room] = matches[0]
            if not selected:
                return
            by_device = {d.device_id: room for room, d in selected.items()}
            requested = set()
            async with listener:
                if not await listener.wait_subscribed():
                    return

                def receive(event):
                    room = by_device.get(event.device_uuid)
                    value = str(event.parameters.get("PM25"))
                    # Retain the deployed reader's acceptance of zero as a valid reading.
                    if room in requested and value.isascii() and value.isdigit():
                        results[room] = int(value)

                listener.add_event_listener(receive, service="aqiStatus")

                async def refresh(room, device):
                    requested.add(room)
                    try:
                        await listener.publish_service_command(
                            device_uuid=device.device_id, service="aqiRefresh",
                            command="refresh", unit_uuid=device.unit_id,
                        )
                        return True
                    except Exception as exc:
                        LOG.warning("MQTT refresh failed for %s: %s", room, type(exc).__name__)
                        return False

                # Both refresh commands share one authenticated client and MQTT listener.
                ok = await asyncio.gather(*(refresh(room, device) for room, device in selected.items()))
                waiting = [room for room, success in zip(selected, ok) if success]
                for _ in range(40):
                    if all(results[room] is not None for room in waiting):
                        break
                    await asyncio.sleep(0.1)

    try:
        await asyncio.wait_for(fetch(), timeout)
    except TimeoutError:
        LOG.warning("Qubo reading timed out")
    except Exception as exc:
        LOG.warning("Qubo connection failed: %s", type(exc).__name__)
    # Report any room that responded even if another one did not.
    return results

async def read_room(room):
    return (await read_rooms((room,))).get(room)

if __name__ == "__main__":
    import sys
    import time
    start = time.monotonic()
    room = sys.argv[1] if len(sys.argv) > 1 else "both rooms"
    rooms = tuple(SUFFIX) if room == "both rooms" else (room,)
    print(asyncio.run(read_rooms(rooms)))
    print("seconds:", round(time.monotonic() - start, 2))
