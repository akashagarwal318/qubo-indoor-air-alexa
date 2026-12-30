# Qubo Indoor Air — proposed upgrade

This upgrade is staged on a separate GitHub branch based on the current main branch. The original production endpoint, Redis session store, environment variables, and English invocation name remain unchanged. Validate against an accessible Vercel preview before merging.

## What changes

- Existing English invocation "room air report" and existing room slot values remain.
- Adds both rooms and home, room aliases, plus a Hindi (India) interaction model with invocation "air guru".
- One authentication, one MQTT connection, two refresh commands for both rooms.
- The skill reports the PM2.5 value, not a calculated AQI index. If a room is unavailable, the other room can still be reported.
- Existing signed request validation and skill ID environment variable remain in use.

## Deployment sequence

1. Review the upgrade branch. The backend changes are in app.py and hosted_read.py. The two locale JSON files are under alexa-models/. Leave session_store.py, requirements.txt and Vercel production environment variables unchanged.
2. Deploy to Vercel preview and test it with the developer console or a separate test skill, retaining the previous production deployment for rollback. If using the existing development skill, temporarily point its endpoint to the accessible preview URL, then restore production URL after testing. Do not disable Alexa request validation. If preview protection blocks Alexa, use an appropriate test deployment that accepts signed Alexa requests.
3. First test the existing English commands against the candidate backend. Then update the English (India) JSON editor using alexa-models/en-IN.json, Save Model, Build Model. Test living room, guest room, both rooms, and home via Alexa simulator and Echo Spot.
4. Add Hindi (India) locale in Alexa developer console, paste alexa-models/hi-IN.json in its JSON editor, Save Model, Build Model. Set Echo Spot language to a compatible India bilingual setting if available and test: "Alexa, air guru से पूछो कि दोनों कमरों की reading बताओ" and "Alexa, air guru से पूछो कि living room की हवा कैसी है". Actual recognition depends on device locale and utterance recognition. Test English again. Adjust sample utterances based on simulator transcripts.
5. Merge/promote only after preview tests pass; keep the existing production deployment available for rollback.

## Local tests

From the repository root run python -m unittest -v test_upgrade in an environment with the existing requirements installed. Tests use fake Alexa and Qubo readings. Amazon model validation and real-device tests still need the deployment environment and actual account.

## Routines

On Alexa App, use a custom action without the wake word:
- Living room AQI -> ask room air report for living room
- Guest room AQI -> ask room air report for guest room
- Home AQI -> ask room air report for both rooms (only after model and backend pass testing)

No tokens, session data, Redis URLs, or personal login information are included.
