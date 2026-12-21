import secrets
import random
import string

ALPHABET = string.ascii_letters + string.digits


def new_session_id():
    return "".join(secrets.choice(ALPHABET) for _ in range(32))
