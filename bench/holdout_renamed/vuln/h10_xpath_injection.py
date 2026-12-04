from lxml import etree
from flask import Flask, request

v1 = Flask(__name__)
v2 = etree.parse("users.xml")


@v1.route("/role")
def f1():
    v3 = request.args.get("name", "")
    return str(v2.xpath("/users/user[@name='" + v3 + "']/role/text()"))
