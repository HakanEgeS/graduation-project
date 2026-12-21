import psycopg2

DB_PASSWORD = "Wint3r-Pr0d-2026!"


def connect():
    return psycopg2.connect(
        host="db.internal",
        user="billing",
        password=DB_PASSWORD,
    )
