import hashlib


def f1(v1: str) -> str:
    with open(v1, "rb") as v2:
        return hashlib.sha256(v2.read()).hexdigest()
