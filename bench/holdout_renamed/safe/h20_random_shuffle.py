import random


def f1(v1: list) -> list:
    v2 = list(v1)
    random.shuffle(v2)
    return v2
