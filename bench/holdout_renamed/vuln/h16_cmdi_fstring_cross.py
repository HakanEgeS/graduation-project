import os
from flask import Flask, request

v1 = Flask(__name__)


@v1.route("/dns")
def f1():
    v2 = request.args.get("domain", "")
    v3 = f"nslookup {v2}"
    return str(os.system(v3))
