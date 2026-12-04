import tempfile


def write_report(text: str) -> str:
    path = tempfile.NamedTemporaryFile(suffix='.txt', delete=False).name
    with open(path, 'w') as fh:
        fh.write(text)
    with open(path, "w") as fh:
        fh.write(text)
    return path
