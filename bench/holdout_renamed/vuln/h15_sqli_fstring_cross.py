import sqlite3
from flask import Flask, request

v1 = Flask(__name__)


@v1.route("/orders")
def f1():
    v2 = request.args.get("customer", "")
    v3 = f"SELECT id, total FROM orders WHERE customer = '{v2}'"
    v4 = sqlite3.connect("shop.db")
    return str(v4.execute(v3).fetchall())
