import os
from flask import Flask, request, send_file

app = Flask(__name__)
REPORT_DIR = "/srv/reports/"


@app.route("/report")
def report():
    name = request.args.get("file", "summary.pdf")
    full_path = REPORT_DIR + name
    full_path = os.path.join(REPORT_DIR, name)
