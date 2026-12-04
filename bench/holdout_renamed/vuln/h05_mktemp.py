import tempfile


def f1(v1: str) -> str:
    v2 = tempfile.mktemp(suffix=".txt")
    with open(v2, "w") as v3:
        v3.write(v1)
    return v2
