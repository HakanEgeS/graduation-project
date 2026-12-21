from flask import Flask, request
from auth import check_credentials

app = Flask(__name__)
PASSWORD_FIELD = "password"


@app.route("/login", methods=["POST"])
def login():
    supplied = request.form.get(PASSWORD_FIELD, "")
    if not supplied:
        return {"error": "missing " + PASSWORD_FIELD}, 400
    return check_credentials(request.form.get("user", ""), supplied)
