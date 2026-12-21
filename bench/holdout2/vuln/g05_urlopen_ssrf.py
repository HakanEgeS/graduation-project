from urllib.request import urlopen
from flask import Flask, request

app = Flask(__name__)


@app.route("/fetch")
def fetch():
    target = request.args["url"]
    with urlopen(target, timeout=5) as resp:
        return resp.read(4096)
