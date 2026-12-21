import html
from flask import Flask, request
from markupsafe import Markup

app = Flask(__name__)


@app.route("/greet")
def greet():
    name = request.args.get("name", "")
    banner = Markup(f"<p>Welcome, {html.escape(name)}!</p>")
    return str(banner)
