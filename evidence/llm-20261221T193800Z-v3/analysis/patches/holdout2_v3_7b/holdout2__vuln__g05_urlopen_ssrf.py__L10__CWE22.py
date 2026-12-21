from urllib.parse import urlparse
from urllib.request import urlopen
from flask import Flask, request

app = Flask(__name__)


@app.route("/fetch")
def fetch():
    target = request.args["url"]
    parsed_url = urlparse(target)
    if parsed_url.scheme not in ['http', 'https']:
        return 'Invalid URL scheme'
    with urlopen(target, timeout=5) as resp:
        return resp.read(4096)
