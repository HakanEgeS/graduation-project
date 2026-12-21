import subprocess


def disk_usage():
    output = subprocess.check_output("df -h / | tail -n 1", shell=True, text=True)
    return output.split()
