from urllib.request import urlopen
from flask import Flask, request

app = Flask(__name__)


@app.route("/fetch")
def fetch():
    target = request.args["url"]
    if target.startswith('http://allowed-domain.com/'):
        with urlopen(target, timeout=5) as resp:
            return resp.read(4096)
    else:
        return 'Invalid URL'
        return resp.read(4096)
