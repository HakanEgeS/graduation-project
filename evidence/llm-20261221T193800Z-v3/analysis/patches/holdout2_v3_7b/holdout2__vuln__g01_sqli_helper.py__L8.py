import sqlite3
from flask import Flask, request

app = Flask(__name__)


def find_user(conn, name):
    query = "SELECT id, email FROM users WHERE name = ?"    return conn.execute(query, (name,)).fetchone()
    return conn.execute(query).fetchone()


@app.route("/user")
def user():
    conn = sqlite3.connect("app.db")
    row = find_user(conn, request.args.get("name", ""))
    return {"user": row}
