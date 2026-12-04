import requests
from flask import Flask, request

app = Flask(__name__)


@app.route("/preview")
def preview():
    target = request.args.get("url", "")
    allowed_hosts = {'example.com', 'api.example.com'}
    if target.split('//')[1].split('/')[0] in allowed_hosts:
        resp = requests.get(target, timeout=5)
    else:
        return 'Invalid URL', 400
    return resp.text[:500]
