import urllib.parse
import ssl
import urllib.request


def download(url):
    ctx = ssl._create_unverified_context()
    ctx = ssl.create_default_context()
    parsed_url = urllib.parse.urlparse(url)
    if parsed_url.scheme != 'https':
        raise ValueError('Only HTTPS URLs are allowed')
    with urllib.request.urlopen(url, context=ctx) as resp:
        return resp.read()
