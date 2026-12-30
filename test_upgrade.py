import asyncio
import os
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

os.environ.setdefault("ALEXA_SKILL_ID", "amzn1.ask.skill.test")
import app
import hosted_read as hosted

def slot(value, resolved_id=None):
    resolutions = None
    if resolved_id:
        candidate = NS(value=NS(id=resolved_id, name=""))
        authority = NS(status=NS(code="ER_SUCCESS_MATCH"), values=[candidate])
        resolutions = NS(resolutions_per_authority=[authority])
    return NS(value=value, resolutions=resolutions)

def handler(raw, locale="en-IN", resolved_id=None):
    response_builder = Mock()
    response_builder.speak.return_value = response_builder
    response_builder.ask.return_value = response_builder
    return NS(request_envelope=NS(request=NS(locale=locale, intent=NS(slots={"Room": slot(raw, resolved_id)}))),
              response_builder=response_builder)

class AlexaTests(unittest.TestCase):
    def test_existing_command(self):
        h = handler("living room")
        with patch("app.read_rooms", new=AsyncMock(return_value={"living room": 42})) as read:
            app.air_quality(h)
        read.assert_awaited_once_with(("living room",))
        h.response_builder.speak.assert_called_once_with("Living room PM 2.5 is 42.")

    def test_both_rooms(self):
        h = handler("home", resolved_id="both")
        with patch("app.read_rooms", new=AsyncMock(return_value={"living room": 42, "guest room": 28})) as read:
            app.air_quality(h)
        read.assert_awaited_once_with(("living room", "guest room"))
        h.response_builder.speak.assert_called_once_with("Living room PM 2.5 is 42. Guest room PM 2.5 is 28.")

    def test_hindi(self):
        h = handler("मेहमानों का कमरा", "hi-IN", "guest")
        with patch("app.read_rooms", new=AsyncMock(return_value={"guest room": 28})):
            app.air_quality(h)
        h.response_builder.speak.assert_called_once_with("Guest room में PM 2.5 की रीडिंग 28 है।")

    def test_missing_room_prompts(self):
        h = handler("")
        with patch("app.read_rooms", new=AsyncMock()) as read:
            app.air_quality(h)
        read.assert_not_awaited()
        h.response_builder.ask.assert_called_once()

    def test_partial_response(self):
        reply = app.make_reply(("living room","guest room"), {"living room": 42,"guest room": None}, "en")
        self.assertIn("42", reply)
        self.assertIn("couldn't get a current reading for the guest room", reply)

class Device:
    def __init__(self, name, uid):
        self.name, self.device_id, self.unit_id = name, uid, "unit"

class FakeListener:
    count = 0
    calls = []
    readings = {"q400": 42, "q500": 28}
    def __init__(self, client):
        type(self).count += 1
    async def seed_state(self):
        return [Device("LivingQ400", "q400"), Device("GuestQ500", "q500")]
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        pass
    async def wait_subscribed(self):
        return True
    def add_event_listener(self, callback, service):
        self.callback = callback
        assert service == "aqiStatus"
    async def publish_service_command(self, device_uuid, service, command, unit_uuid):
        type(self).calls.append(device_uuid)
        assert service=="aqiRefresh" and command=="refresh" and unit_uuid=="unit"
        if device_uuid in self.readings:
            self.callback(NS(device_uuid=device_uuid, parameters={"PM25":self.readings[device_uuid]}))

class FakeClient:
    def __init__(self, auth):
        pass
    async def __aenter__(self):
        return self
    async def __aexit__(self, *args):
        pass

class DeviceTests(unittest.IsolatedAsyncioTestCase):
    async def test_one_mqtt_session_and_two_refresh_commands(self):
        FakeListener.count = 0
        FakeListener.calls = []
        with patch("session_store.load_auth", new=AsyncMock()) as auth, patch.object(hosted,"QuboClient",FakeClient), patch.object(hosted,"QuboMqttListener",FakeListener), patch.object(hosted,"QuboAirPurifier",Device):
            results = await hosted.read_rooms(("living room","guest room"))
        auth.assert_awaited_once()
        self.assertEqual(results, {"living room":42,"guest room":28})
        self.assertEqual(FakeListener.count, 1)
        self.assertCountEqual(FakeListener.calls, ["q400","q500"])

    async def test_zero_reading(self):
        with patch.dict(FakeListener.readings, {"q400":0}), patch("session_store.load_auth",new=AsyncMock()), patch.object(hosted,"QuboClient",FakeClient), patch.object(hosted,"QuboMqttListener",FakeListener), patch.object(hosted,"QuboAirPurifier",Device):
            results = await hosted.read_rooms(("living room",))
        self.assertEqual(results, {"living room":0})

    async def test_timeout_retains_partial(self):
        with patch.dict(FakeListener.readings, {"q400":42}, clear=True), patch("session_store.load_auth",new=AsyncMock()), patch.object(hosted,"QuboClient",FakeClient), patch.object(hosted,"QuboMqttListener",FakeListener), patch.object(hosted,"QuboAirPurifier",Device):
            results = await hosted.read_rooms(("living room","guest room"),timeout=0.15)
        self.assertEqual(results, {"living room":42,"guest room":None})

if __name__=="__main__":
    unittest.main(verbosity=2)
