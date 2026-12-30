"""Alexa endpoint for Qubo room readings (en-IN and hi-IN)."""
import asyncio
import logging
import os
from flask import Flask
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.utils import is_request_type, is_intent_name
from flask_ask_sdk.skill_adapter import SkillAdapter
from hosted_read import read_rooms

app = Flask(__name__)
sb = SkillBuilder()
LOG = logging.getLogger(__name__)
ROOMS = ("living room", "guest room")
BY_ID = {"living": "living room", "guest": "guest room", "both": "both rooms"}
ALIASES = {
    "living room": "living room", "living": "living room", "lounge": "living room",
    "guest room": "guest room", "guest": "guest room", "guest bedroom": "guest room",
    "both rooms": "both rooms", "both": "both rooms", "all rooms": "both rooms",
    "home": "both rooms", "whole house": "both rooms",
    "बैठक": "living room", "बैठक का कमरा": "living room", "लिविंग रूम": "living room",
    "मेहमानों का कमरा": "guest room", "गेस्ट रूम": "guest room",
    "दोनों कमरे": "both rooms", "दोनों कमरों": "both rooms",
    "घर": "both rooms", "पूरा घर": "both rooms",
}
PROMPTS = {
    "en": "Which room? Living room, guest room, or both rooms?",
    "hi": "किस कमरे की रीडिंग चाहिए? Living room, guest room, या दोनों कमरे?",
}
LABELS = {"living room": "Living room", "guest room": "Guest room"}

def language(h):
    return "hi" if (h.request_envelope.request.locale or "").startswith("hi") else "en"

def resolve_room(slot):
    if slot is None:
        return None
    resolutions = getattr(slot, "resolutions", None)
    for authority in getattr(resolutions, "resolutions_per_authority", None) or ():
        code = getattr(getattr(authority, "status", None), "code", None)
        if getattr(code, "value", code) != "ER_SUCCESS_MATCH":
            continue
        matches = []
        for entry in authority.values or ():
            value = entry.value
            canonical = BY_ID.get(value.id) or ALIASES.get((value.name or "").casefold())
            if canonical and canonical not in matches:
                matches.append(canonical)
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            return None
    return ALIASES.get((slot.value or "").strip().casefold())

def make_reply(rooms, values, lang):
    lines = []
    for room in rooms:
        label = LABELS[room]
        value = values.get(room)
        if lang == "hi":
            lines.append(f"{label} में PM 2.5 की रीडिंग {value} है।" if value is not None
                         else f"{label} की ताज़ा रीडिंग उपलब्ध नहीं है।")
        else:
            lines.append(f"{label} PM 2.5 is {value}." if value is not None
                         else f"I couldn't get a current reading for the {room}.")
    return " ".join(lines)

def prompt(h):
    message = PROMPTS[language(h)]
    return h.response_builder.speak(message).ask(message).response

@sb.request_handler(is_request_type("LaunchRequest"))
def launch(h):
    return prompt(h)

@sb.request_handler(is_intent_name("GetAirQualityIntent"))
def air_quality(h):
    slot = (h.request_envelope.request.intent.slots or {}).get("Room")
    room = resolve_room(slot)
    if room is None:
        return prompt(h)
    rooms = ROOMS if room == "both rooms" else (room,)
    try:
        values = asyncio.run(read_rooms(rooms))
    except Exception as exc:
        LOG.warning("Qubo reading failed: %s", type(exc).__name__)
        values = {}
    return h.response_builder.speak(make_reply(rooms, values, language(h))).response

@sb.request_handler(is_intent_name("AMAZON.HelpIntent"))
def help_intent(h):
    return prompt(h)

@sb.request_handler(is_intent_name("AMAZON.FallbackIntent"))
def fallback(h):
    return prompt(h)

@sb.request_handler(is_intent_name("HelloWorldIntent"))
def hello(h):
    return prompt(h)

@sb.request_handler(is_intent_name("AMAZON.CancelIntent"))
def cancel(h):
    return h.response_builder.speak("ठीक है।" if language(h) == "hi" else "Okay.").response

@sb.request_handler(is_intent_name("AMAZON.StopIntent"))
def stop(h):
    return cancel(h)

@sb.request_handler(is_request_type("SessionEndedRequest"))
def session_ended(h):
    return h.response_builder.response

# Preserve the original Alexa skill ID and signed request validation.
adapter = SkillAdapter(skill=sb.create(), skill_id=os.environ["ALEXA_SKILL_ID"], app=app)
adapter.register(app=app, route="/")
