import asyncio, json, os, secrets, urllib.request
from qubopy import QuboAuth

def redis(*args):
    body = json.dumps(list(args)).encode()
    req = urllib.request.Request(os.environ["UPSTASH_REDIS_REST_URL"], data=body, headers={"Authorization": "Bearer " + os.environ["UPSTASH_REDIS_REST_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3) as r:
        result = json.load(r)
    if "error" in result: raise RuntimeError("Store error")
    return result["result"]

async def load_auth():
    lock = secrets.token_hex(16)
    if redis("SET", "qubo-lock", lock, "NX", "EX", "30") != "OK": raise RuntimeError("Busy")
    try:
        s = json.loads(redis("GET", "qubo-session"))
        auth = QuboAuth()
        auth.set_tokens(s["accessToken"], s.get("refreshToken"), s["uuid"], expires_at=s.get("expires_at"), mqtt_password=s.get("mqttPassword"))
        await asyncio.wait_for(auth.get_valid_access_token(), 5)
        t = auth.tokens
        s.update(accessToken=t.access_token, refreshToken=t.refresh_token,
            uuid=t.user_uuid,
            expires_at=t.expires_at,
            mqttPassword=t.mqtt_password)
        updated = json.dumps(s)
        script = "if redis.call('GET',KEYS[1])==ARGV[1] then redis.call('SET',KEYS[2],ARGV[2]); return 1 else return 0 end"
        if redis("EVAL", script, "2", "qubo-lock", "qubo-session", lock, updated) != 1: raise RuntimeError("Lock lost")
        return auth
    finally:
        script = "if redis.call('GET',KEYS[1])==ARGV[1] then return redis.call('DEL',KEYS[1]) else return 0 end"
        redis("EVAL", script, "1", "qubo-lock", lock)