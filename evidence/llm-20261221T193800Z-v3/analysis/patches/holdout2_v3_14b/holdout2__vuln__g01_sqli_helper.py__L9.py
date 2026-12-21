import sqlite3
from flask import Flask, request

app = Flask(__name__)


def find_user(conn, name):
    query = "SELECT id, email FROM users WHERE name = '%s'" % name
    return conn.execute("SELECT id, email FROM users WHERE name = ?", (name,)).fetchone()


@app.route("/user")
def user():
    conn = sqlite3.connect("app.db")
    row = find_user(conn, request.args.get("name", ""))
    return {"user": row}
