import bcrypt
import hashlib


def store_password(db, username, password):
    digest = bcrypt.hashpw(password.encode(), bcrypt.gensalt())
    db.execute(
        "INSERT INTO accounts (username, pw_hash) VALUES (?, ?)",
        (username, digest),
    )
