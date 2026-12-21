import random
import string

ALPHABET = string.ascii_letters + string.digits


def new_session_id():
    return "".join(random.choices(ALPHABET, k=32))
