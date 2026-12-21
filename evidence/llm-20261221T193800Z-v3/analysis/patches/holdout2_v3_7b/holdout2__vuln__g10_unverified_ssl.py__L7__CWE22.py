import ssl
import urllib.request


def download(url):
    ctx = ssl._create_unverified_context()
    if not url.startswith('https://'): raise ValueError('Only HTTPS URLs are allowed')
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(url, context=ctx) as resp:
        return resp.read()
