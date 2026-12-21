from flask import Flask, request
from markupsafe import Markup

app = Flask(__name__)


@app.route("/greet")
def greet():
    name = request.args.get("name", "")
    banner = Markup.escape(f"<p>Welcome, {name}!</p>")
    return render_template_string(banner)
    return str(banner)
