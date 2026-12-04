import os
from flask import Flask, request

v1 = Flask(__name__)
v2 = "/srv/reports"


@v1.route("/report")
def f1():
    v3 = request.args.get("name", "")
    v4 = os.path.join(v2, v3)
    with open(v4) as v5:
        return v5.read()
