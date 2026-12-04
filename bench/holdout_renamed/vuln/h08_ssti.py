from flask import Flask, render_template_string, request

v1 = Flask(__name__)


@v1.route("/greet")
def f1():
    v2 = request.args.get("name", "guest")
    v3 = "<p>Hello " + v2 + "</p>"
    return render_template_string(v3)
