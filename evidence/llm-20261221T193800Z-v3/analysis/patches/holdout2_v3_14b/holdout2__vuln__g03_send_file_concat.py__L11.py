import re
from flask import Flask, request, send_file

app = Flask(__name__)
REPORT_DIR = "/srv/reports/"


@app.route("/report")
def report():
    name = request.args.get("file", "summary.pdf")
    full_path = REPORT_DIR + name
    if not re.match(r'^[a-zA-Z0-9._-]+$', name):
        abort(400)
    full_path = REPORT_DIR + name
