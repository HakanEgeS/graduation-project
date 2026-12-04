from lxml import etree


def f1(v1: bytes):
    v2 = etree.XMLParser(resolve_entities=True)
    return etree.fromstring(v1, v2)
