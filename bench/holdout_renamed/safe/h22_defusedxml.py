from defusedxml import ElementTree


def f1(v1: bytes):
    return ElementTree.fromstring(v1)
