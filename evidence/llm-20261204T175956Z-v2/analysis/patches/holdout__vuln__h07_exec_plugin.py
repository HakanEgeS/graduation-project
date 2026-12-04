from flask import Flask, request

app = Flask(__name__)


@app.route("/plugin", methods=["POST"])
def run_plugin():
    source = request.form["code"]
    scope = {}
    # TODO: Implement a safer alternative to exec()
    # For example, use a whitelist of allowed functions and evaluate only those
    # Alternatively, consider using a safer library or framework that provides a safer way to execute dynamic code.
    return str(scope.get("result"))
