import yaml
from flask import Flask, request

app = Flask(__name__)


@app.route("/import", methods=["POST"])
def import_config():
    body = request.get_data(as_text=True)
    config = yaml.unsafe_load(body)
    return {"keys": list(config)}
