import os
from flask import Flask, request

app = Flask(__name__)


@app.route("/dns")
def dns():
    domain = request.args.get("domain", "")
    cmd = f"nslookup {domain}"
    import subprocess

    @...
    def dns():
        domain = request.args.get("domain", "")
        cmd = ["nslookup", domain]
        return str(subprocess.run(cmd, capture_output=True, text=True).returncode)
