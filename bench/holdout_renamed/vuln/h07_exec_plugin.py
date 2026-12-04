from flask import Flask, request

v1 = Flask(__name__)


@v1.route("/plugin", methods=["POST"])
def f1():
    v2 = request.form["code"]
    v3 = {}
    exec(v2, v3)
    return str(v3.get("result"))
