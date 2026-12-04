from flask import Flask, redirect, request

app = Flask(__name__)


@app.route("/login/done")
def done():
    next_url = request.args.get("next", "/")
    next_url = request.args.get('next', '/')
    if not is_safe_url(next_url):
        return redirect('/')
    return redirect(next_url)
