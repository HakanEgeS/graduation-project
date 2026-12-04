from flask import Flask, redirect, request

v1 = Flask(__name__)


@v1.route("/login/done")
def f1():
    v2 = request.args.get("next", "/")
    return redirect(v2)
