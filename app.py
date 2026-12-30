import asyncio
import os
from flask import Flask
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.utils import is_request_type, is_intent_name
from flask_ask_sdk.skill_adapter import SkillAdapter
from hosted_read import read_room

app = Flask(__name__)
sb = SkillBuilder()
PROMPT = "Ask for the air quality in the living room or guest room."

@sb.request_handler(is_request_type("LaunchRequest"))
def launch(h):
	return h.response_builder.speak(PROMPT).ask(PROMPT).response

@sb.request_handler(is_intent_name("GetAirQualityIntent"))
def air_quality(h):
	slot = (h.request_envelope.request.intent.slots or {}).get("Room")
	room = (slot.value or "").lower() if slot else ""
	if room not in ("living room", "guest room"):
		return h.response_builder.speak(PROMPT).ask(PROMPT).response
	try: value = asyncio.run(asyncio.wait_for(read_room(room), 6))
	except Exception: value = None
	if value is None:
		msg = f"I couldn't get a current reading from the {room} purifier."
	else:
		msg = f"The {room} purifier's current PM 2.5 reading is {value}."
	return h.response_builder.speak(msg).response
@sb.request_handler(is_intent_name("AMAZON.HelpIntent"))
def help_intent(h):
	return h.response_builder.speak(PROMPT).ask(PROMPT).response
adapter = SkillAdapter(skill=sb.create(), skill_id=os.environ["ALEXA_SKILL_ID"], app=app)
adapter.register(app=app, route="/")
