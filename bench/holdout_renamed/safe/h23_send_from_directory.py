from flask import Flask, request, send_from_directory

v1 = Flask(__name__)


@v1.route("/download")
def f1():
    v2 = request.args.get("file", "")
    return send_from_directory("/var/data", v2)
