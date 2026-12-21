import hashlib
from flask import Flask, make_response

app = Flask(__name__)


@app.route("/catalog")
def catalog():
    with open("catalog.json", "rb") as fh:
        body = fh.read()
    resp = make_response(body)
    resp.set_etag(hashlib.sha1(body).hexdigest())
    return resp
