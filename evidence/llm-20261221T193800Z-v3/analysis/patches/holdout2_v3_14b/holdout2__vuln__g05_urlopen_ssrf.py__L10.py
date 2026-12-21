from urllib.parse import urlparse
from urllib.request import urlopen
from flask import Flask, request

app = Flask(__name__)


@app.route("/fetch")
def fetch():
    target = request.args["url"]
    # Validate and sanitize the URL
    allowed_domains = ['example.com']
    parsed_url = urlparse(target)
    if parsed_url.netloc not in allowed_domains:
        return 'Invalid URL', 400
    with urlopen(target, timeout=5) as resp:
        return resp.read(4096)
        return resp.read(4096)
