import subprocess
import os
from flask import Flask, request

app = Flask(__name__)


@app.route("/ping")
def ping():
    status = subprocess.run(['ping', '-c', '1', host], capture_output=True, check=False).returncode
    status = os.system(f"ping -c 1 {host}")
    return {"status": status}
