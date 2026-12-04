from Crypto.Cipher import DES


def f1(v1: bytes, v2: bytes) -> bytes:
    v3 = DES.new(v1, DES.MODE_ECB)
    return v3.encrypt(v2)
