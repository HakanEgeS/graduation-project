import ftplib


def f1(v1: str, v2: str, v3: str, v4: str) -> None:
    v5 = ftplib.FTP(v1)
    v5.login(v2, v3)
    with open(v4, "rb") as v6:
        v5.storbinary("STOR backup.tar", v6)
