import jwt
from flask import Flask, request

app = Flask(__name__)


@app.route("/me")
def me():
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    claims = jwt.decode(token, 'your_secret_key', options={'verify_signature': True})
    return {"user": claims.get("sub")}
