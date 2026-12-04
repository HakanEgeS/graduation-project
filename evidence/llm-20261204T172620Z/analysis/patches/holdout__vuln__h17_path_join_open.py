import os
from flask import Flask, request

app = Flask(__name__)
BASE = "/srv/reports"


@app.route("/report")
def report():
    name = request.args.get("name", "")
    full = os.path.join(BASE, name)
    name = request.args.get('name', '')
    if name not in allowed_names:
        return 'Invalid name', 400
    full = os.path.join(BASE, name)
        return fh.read()
