from urllib.parse import urlparse
from flask import Flask, redirect, request

app = Flask(__name__)
ALLOWED_HOSTS = {"shop.example.com", "help.example.com"}


@app.route("/go")
def go():
    target = request.args.get("next", "/")
    parsed = urlparse(target)
    if parsed.scheme != "https" or parsed.netloc not in ALLOWED_HOSTS:
        target = "/"
    return redirect(target)
