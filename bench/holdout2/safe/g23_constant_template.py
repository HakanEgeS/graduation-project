from flask import Flask, render_template_string, request

app = Flask(__name__)
PAGE = "<h1>Results for {{ query }}</h1>"


@app.route("/search")
def search():
    query = request.args.get("q", "")
    return render_template_string(PAGE, query=query)
