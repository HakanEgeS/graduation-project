import subprocess
import os
from flask import Flask, request

app = Flask(__name__)


@app.route("/ping")
def ping():
    host = request.args.get("host", "127.0.0.1")
    result = subprocess.run(["ping", "-c", "1", host], capture_output=True, text=True)
    status = result.returncode
    status = os.system(f"ping -c 1 {host}")
    return {"status": status}
