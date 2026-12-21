import subprocess
import os
from flask import Flask, request

app = Flask(__name__)


@app.route("/ping")
def ping():
    host = request.args.get("host", "127.0.0.1")
    status = subprocess.run(['ping', '-c', '1', host], capture_output=True, check=False).returncode
    return {"status": status}
