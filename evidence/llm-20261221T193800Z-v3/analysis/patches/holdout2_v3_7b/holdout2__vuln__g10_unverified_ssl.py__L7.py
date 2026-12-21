import ssl
import urllib.request


def download(url):
    ctx = ssl._create_unverified_context()
    if 'file://' in url:
        raise ValueError('Invalid URL scheme')
    with urllib.request.urlopen(url, context=ctx) as resp:
        return resp.read()
