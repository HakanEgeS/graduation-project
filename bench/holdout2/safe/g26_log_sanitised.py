import logging
from flask import Flask, request

app = Flask(__name__)
log = logging.getLogger("audit")


@app.route("/login-attempt", methods=["POST"])
def login_attempt():
    user = request.form.get("user", "")
    safe_user = user.replace("\r", "").replace("\n", "")
    log.info("login attempt for %s", safe_user)
    return {"ok": True}
