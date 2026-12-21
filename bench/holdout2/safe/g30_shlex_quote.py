import shlex
import subprocess


def archive(folder: str) -> int:
    command = "tar -czf backup.tgz -- " + shlex.quote(folder)
    return subprocess.call(command, shell=True)
