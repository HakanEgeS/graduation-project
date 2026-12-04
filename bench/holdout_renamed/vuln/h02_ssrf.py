import requests
from flask import Flask, request

v1 = Flask(__name__)


@v1.route("/preview")
def f1():
    v2 = request.args.get("url", "")
    v3 = requests.get(v2, timeout=5)
    return v3.text[:500]
