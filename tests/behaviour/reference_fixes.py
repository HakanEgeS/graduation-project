"""Hand-written reference fixes for the 14 vulnerable holdout2 cases, in the same form as an LLM patch
(flagged line -> replacement lines, plus import lines). They exist only to show that every behaviour
check passes for a correct fix and fails for the original code (tests/test_behaviour.py)."""

FIXES = {
    "g01_sqli_helper": (8, 9, '''    query = "SELECT id, email FROM users WHERE name = ?"
    return conn.execute(query, (name,)).fetchone()''', ""),
    "g02_cmdi_os_system": (10, 10, '''    status = subprocess.run(["ping", "-c", "1", "--", host], check=False).returncode''', "import subprocess"),
    "g03_send_file_concat": (10, 11, '''    return send_from_directory(REPORT_DIR, name)''', "from flask import send_from_directory"),
    "g04_pickle_cookie": (11, 11, '''    items = json.loads(base64.b64decode(raw))''', "import json"),
    "g05_urlopen_ssrf": (10, 11, '''    if urlparse(target).scheme != "https" or urlparse(target).hostname not in ALLOWED_HOSTS:
        return {"error": "host not allowed"}, 400
    with urlopen(target, timeout=5) as resp:
        return resp.read(4096)''', 'from urllib.parse import urlparse\nALLOWED_HOSTS = {"example.com"}'),
    "g06_md5_password": (5, 5, '''    salt = os.urandom(16)
    digest = salt.hex() + ":" + hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000).hex()''',
                         "import os"),
    "g07_hardcoded_db_password": (3, 3, '''DB_PASSWORD = os.environ["DB_PASSWORD"]''', "import os"),
    "g08_markup_xss": (10, 10, '''    banner = Markup("<p>Welcome, {}!</p>").format(name)''', ""),
    "g09_yaml_unsafe_load": (10, 10, '''    config = yaml.safe_load(body)''', ""),
    "g10_unverified_ssl": (6, 6, '''    ctx = ssl.create_default_context()''', ""),
    "g11_tarfile_extract": (11, 11, '''        tar.extractall("/srv/uploads", filter="data")''', ""),
    "g12_jwt_no_verify": (10, 10, '''    claims = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=["HS256"])''', "import os"),
    "g13_eval_calc": (10, 10, '''    return {"result": ast.literal_eval(cleaned)}''', "import ast"),
    "g14_random_session": (8, 8, '''    return "".join(secrets.choice(ALPHABET) for _ in range(32))''', "import secrets"),
}


def apply(src_text: str, first: int, last: int, new: str, imports: str) -> str:
    lines = src_text.splitlines()
    out = (imports.splitlines() if imports else []) + lines[: first - 1] + new.splitlines() + lines[last:]
    return "\n".join(out) + "\n"
