import hashlib
import json


def cache_key(params: dict) -> str:
    payload = json.dumps(params, sort_keys=True).encode()
    return hashlib.md5(payload, usedforsecurity=False).hexdigest()
