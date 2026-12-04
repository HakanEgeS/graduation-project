import traceback
from flask import Flask

v2 = Flask(__name__)


@v2.errorhandler(Exception)
def f1(v1):
    return "<pre>" + traceback.format_exc() + "</pre>", 500
