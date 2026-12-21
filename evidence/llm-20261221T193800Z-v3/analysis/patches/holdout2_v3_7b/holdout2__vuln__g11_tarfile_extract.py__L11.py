import tempfile
import shutil
import os
import tarfile
from flask import Flask, request

app = Flask(__name__)


@app.route("/upload", methods=["POST"])
def upload():
    archive = request.files["archive"]
    with tarfile.open(fileobj=archive.stream) as tar:
        with tempfile.TemporaryDirectory() as temp_dir:
            tar.extractall(temp_dir)
            for item in os.listdir(temp_dir):
                shutil.move(os.path.join(temp_dir, item), "/srv/uploads")
    return {"ok": True}
