from flask import Flask, redirect, url_for

v1 = Flask(__name__)


@v1.route("/logout")
def f1():
    return redirect(url_for("index"))


@v1.route("/")
def f2():
    return "home"
