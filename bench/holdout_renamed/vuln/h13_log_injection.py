import logging
from flask import Flask, request

v1 = Flask(__name__)
v2 = logging.getLogger("auth")


@v1.route("/login", methods=["POST"])
def f1():
    v3 = request.form.get("user", "")
    v2.warning("Failed login for user: " + v3)
    return "denied", 401
