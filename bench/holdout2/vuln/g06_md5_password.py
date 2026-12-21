import hashlib


def store_password(db, username, password):
    digest = hashlib.md5(password.encode()).hexdigest()
    db.execute(
        "INSERT INTO accounts (username, pw_hash) VALUES (?, ?)",
        (username, digest),
    )
