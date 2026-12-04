import ldap
from flask import Flask, request

v1 = Flask(__name__)


@v1.route("/user")
def f1():
    v2 = request.args.get("uid", "")
    v3 = ldap.initialize("ldap://directory.local")
    v4 = "(uid=" + v2 + ")"
    return str(v3.search_s("dc=example,dc=com", ldap.SCOPE_SUBTREE, v4))
