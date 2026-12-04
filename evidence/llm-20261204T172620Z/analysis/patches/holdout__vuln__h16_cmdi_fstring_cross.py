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
        domain = request.args.get('domain', '')
        result = subprocess.run(['nslookup', domain], capture_output=True, text=True)
        return result.stdout
