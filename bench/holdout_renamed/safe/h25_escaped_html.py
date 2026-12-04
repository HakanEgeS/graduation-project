from flask import Flask, request
from markupsafe import escape

v1 = Flask(__name__)


@v1.route("/hello")
def f1():
    v2 = request.args.get("name", "")
    return "<h1>Hello " + str(escape(v2)) + "</h1>"
