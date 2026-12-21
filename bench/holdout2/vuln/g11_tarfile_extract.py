import tarfile
from flask import Flask, request

app = Flask(__name__)


@app.route("/upload", methods=["POST"])
def upload():
    archive = request.files["archive"]
    with tarfile.open(fileobj=archive.stream) as tar:
        tar.extractall("/srv/uploads")
    return {"ok": True}
