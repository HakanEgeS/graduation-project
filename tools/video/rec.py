import json, subprocess, sys, time, os
cmd, out = sys.argv[1], sys.argv[2]
env = dict(os.environ, SEMGREP_ENABLE_VERSION_CHECK="0", PYTHONUNBUFFERED="1", COLUMNS="110")
t0 = time.time(); lines = []
p = subprocess.Popen(cmd, shell=True, cwd="/home/claude/repo", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
for l in p.stdout:
    lines.append([round(time.time() - t0, 2), l.rstrip("\n")])
p.wait()
json.dump({"cmd": cmd, "rc": p.returncode, "lines": lines, "total": round(time.time() - t0, 2)}, open(out, "w"), indent=0)
print(out, p.returncode, len(lines), round(time.time() - t0, 1))
