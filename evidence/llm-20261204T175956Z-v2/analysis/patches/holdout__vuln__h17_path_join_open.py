import os
from flask import Flask, request

app = Flask(__name__)
BASE = "/srv/reports"


@app.route("/report")
def report():
    name = request.args.get("name", "")
    full = os.path.join(BASE, name)
    full = os.path.join(BASE, os.path.basename(name))
    if not full.startswith(BASE):
        return 'Invalid filename', 400
        return fh.read()
