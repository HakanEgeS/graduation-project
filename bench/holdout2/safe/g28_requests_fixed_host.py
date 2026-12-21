import requests
from flask import Flask, request

app = Flask(__name__)
API_BASE = "https://api.example.com"


@app.route("/order")
def order():
    order_id = int(request.args.get("id", "0"))
    resp = requests.get(f"{API_BASE}/orders/{order_id}", timeout=5)
    return resp.json()
