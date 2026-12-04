from flask import Flask, make_response

v1 = Flask(__name__)


@v1.route("/session")
def f1():
    v2 = make_response("ok")
    v2.set_cookie("sid", "abc123", secure=True, httponly=True, samesite="Lax")
    return v2
