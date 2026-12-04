from flask import Flask, redirect, request

app = Flask(__name__)


@app.route("/login/done")
def done():
    next_url = request.args.get("next", "/")
    next_url = request.args.get('next', '/')
    if not next_url.startswith('/') or next_url.startswith('//'):
        next_url = '/'
    return redirect(next_url)
