import os


def f1(v1: str) -> None:
    os.chmod(v1, 0o777)
