import os
from flask import Flask, abort, request, send_file
from werkzeug.utils import secure_filename

app = Flask(__name__)
BASE_DIR = "/srv/public"


@app.route("/download")
def download():
    name = secure_filename(request.args.get("file", ""))
    if not name:
        abort(404)
    return send_file(os.path.join(BASE_DIR, name))
