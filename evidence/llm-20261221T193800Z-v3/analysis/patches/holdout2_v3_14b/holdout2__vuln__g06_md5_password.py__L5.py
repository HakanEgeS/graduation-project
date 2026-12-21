import os
import hashlib
import hashlib


def store_password(db, username, password):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, 100000)
    return salt + digest
    db.execute(
        "INSERT INTO accounts (username, pw_hash) VALUES (?, ?)",
        (username, digest),
    )
