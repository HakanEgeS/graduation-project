import os
import psycopg2

DB_PASSWORD = os.getenv('DB_PASSWORD')


def connect():
    return psycopg2.connect(
        host="db.internal",
        user="billing",
        password=DB_PASSWORD,
    )
