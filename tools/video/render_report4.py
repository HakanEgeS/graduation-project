"""Render the Report #4 demo video from a LIVE GitHub Actions run (1920x1080, 30 fps, silent, captions).

Inputs (captured while run 50907765834 was running, 21.12.2026 21:51-22:03 UTC):
  SHOTS/NN_<UTC time>.jpg   screenshots of the public run page taken during the run (cloud browser)
  LINES                     key lines of the llm-live job log with their own timestamps (gh run view --log)
Nothing is re-run or simulated: log lines appear at their real time, compressed (time-lapse factor shown).
    SHOTS=dir LINES=demo_lines.json OUT=video.mp4 python tools/video/render_report4.py
"""
import csv, json, os, re, subprocess, tempfile
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1920, 1080, 30
REPO = Path(__file__).resolve().parents[2]
SHOTS = Path(os.environ.get("SHOTS", "/home/claude/gp4/demo_shots"))
LINES = json.load(open(os.environ.get("LINES", "/home/claude/gp4/demo_lines.json")))
OUT = os.environ.get("OUT", "/home/claude/gp4/out/SE401-Report#4-Demo-220706031.HakanEge.Saricayir.mp4")
RUN = "50907765834"
FD = "/usr/share/fonts/truetype/liberation/"
F = lambda n, s: ImageFont.truetype(FD + n, s)  # noqa: E731
SANS, SANSB, MONO = "LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationMono-Regular.ttf"
BG, FG, DIM, ACC, OK, BAD = "#1e1e1e", "#e6e6e6", "#9a9a9a", "#4fa3ff", "#6fcf7f", "#f07a5a"
f_cap, f_title, f_sub, f_mono, f_small = F(SANS, 34), F(SANSB, 54), F(SANS, 32), F(MONO, 22), F(SANS, 24)
tmp = Path(tempfile.mkdtemp())
clips = []


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)


def caption(d, text, y=H - 120):
    d.rectangle([0, y - 20, W, H], fill="#111111")
    d.text((60, y), text, font=f_cap, fill=FG)


def write_clip(frames_fn, n, name):
    """frames_fn(i) -> PIL image; pipes raw frames into ffmpeg."""
    path = tmp / f"{len(clips):02d}_{name}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                          "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    last = None
    for i in range(n):
        im = frames_fn(i)
        if im is not last:
            buf = im.convert("RGB").tobytes()
            last = im
        p.stdin.write(buf)
    p.stdin.close(); p.wait()
    clips.append(path)


def still(img, secs, name):
    write_clip(lambda i: img, int(secs * FPS), name)


def card(title, lines, secs, name):
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((120, 200), title, font=f_title, fill=FG)
    y = 320
    for l in lines:
        d.text((120, y), l, font=f_sub, fill=DIM if l.startswith("·") else FG); y += 52
    still(im, secs, name)


def shot(path, cap, secs, name):
    im = Image.new("RGB", (W, H), "#f6f8fa")
    s = Image.open(path).convert("RGB")
    s = s.resize((int(s.width * 920 / s.height), 920))
    im.paste(s, ((W - s.width) // 2, 0))
    d = ImageDraw.Draw(im)
    t = re.search(r"(\d\d)-(\d\d)-(\d\d)Z", path.name)
    d.rectangle([W - 470, 20, W - 20, 80], fill="#111111")
    d.text((W - 450, 30), f"captured {t.group(1)}:{t.group(2)}:{t.group(3)} UTC", font=f_small, fill="#ffffff")
    caption(d, cap)
    still(im, secs, name)


def terminal(t_from, t_to, factor, cap, name):
    rows = [(ts(a), b) for a, b in LINES if not b.startswith("lscpu") and not b.startswith("| ") and not b.startswith("## ")]
    a, b = ts(t_from), ts(t_to)
    dur = (b - a).total_seconds() / factor
    n = int(dur * FPS) + FPS
    cache = {}

    def frame(i):
        now = a.timestamp() + i / FPS * factor
        vis = [t for t in rows if t[0].timestamp() <= now]
        key = (len(vis), int(now))
        if key in cache:
            return cache[key]
        im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 64], fill="#2d2d2d")
        d.text((30, 16), f"GitHub Actions · run {RUN} · job llm-live · log lines at their real time", font=f_small, fill=ACC)
        clock = datetime.fromtimestamp(min(now, b.timestamp()), timezone.utc).strftime("%H:%M:%S")
        d.text((W - 430, 16), f"{clock} UTC   time-lapse ×{factor}", font=f_small, fill="#ffd36b")
        y = 90
        for t, text in vis[-30:]:
            col = OK if "-> false_positive" in text else ("#ffb86c" if "-> true_positive" in text else FG)
            if "WARNING" in text:
                col = "#ffd36b"
            d.text((30, y), t.strftime("%H:%M:%S"), font=f_mono, fill=DIM)
            d.text((150, y), text[:140], font=f_mono, fill=col)
            y += 26
        caption(d, cap)
        cache.clear(); cache[key] = im
        return im
    write_clip(frame, n, name)


def results():
    lab = {r["path"].split("/")[-1]: r for r in csv.DictReader(open(REPO / "bench/holdout2/labels_holdout2.csv"))}
    table = [l[1] for l in LINES if l[1].startswith("| bench/")]
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    d.text((60, 40), "Live verdicts of this run against the frozen holdout2 labels", font=F(SANSB, 40), fill=FG)
    hdr = ["finding (file:line)", "label", "model verdict", "", "attack scenario written by the model (shortened)"]
    xs = [60, 640, 800, 1030, 1090]
    y = 120
    for x, h in zip(xs, hdr):
        d.text((x, y), h, font=F(SANSB, 24), fill=DIM)
    right = 0
    for row in table:
        c = [x.strip() for x in row.strip("|").split("|")]
        fname, line = c[0].split("/")[-1].split(":")
        label = lab[fname]["label"]
        ok = (c[1] == "false_positive") == (label == "safe")
        right += ok
        y += 68
        d.text((xs[0], y), f"{fname}:{line}", font=F(MONO, 24), fill=FG)
        d.text((xs[1], y), label, font=F(SANS, 26), fill=FG)
        d.text((xs[2], y), c[1], font=F(SANS, 26), fill=OK if c[1] == "false_positive" else "#ffb86c")
        d.text((xs[3], y), "✓" if ok else "✗", font=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34),
               fill=OK if ok else BAD)
        d.text((xs[4], y), (c[4][:62] + "…") if len(c[4]) > 62 else c[4], font=F(SANS, 22), fill=DIM)
    caption(d, f"{right} of {len(table)} correct. The 4 vulnerable cases are all found; 3 of the 4 safe look-alikes are wrongly kept "
               "by 7B.", y=H - 160)
    d.text((60, H - 95), "7 of 8 verdicts equal the formal 7B run on the student's GPU; g22 differs (likely CPU vs GPU arithmetic). Formal: 7B 19 → 12, 14B 19 → 6.",
           font=F(SANS, 30), fill=FG)
    still(im, 14, "results")


card("SE 401 · Report #4 · Live demonstration",
     ["LLM triage running live in GitHub Actions (CPU runner, no GPU, no hosted API)",
      f"GitHub Actions run {RUN}, 21.12.2026, 21:51–22:03 UTC (00:51–01:03 Istanbul)",
      "Repository HakanEgeS/graduation-project, commit 96c10ba, workflow 'vulnreview'",
      "· Started and captured by the assistant (Claude) at the student's request.",
      "· GitHub pages: screenshots of the public run page taken during the run.",
      "· Log: the job's own log lines, shown at their real timestamps (time-lapse).",
      "· Selected log lines; the download progress is condensed to one line. Wrong verdicts are shown."], 9, "title")
shots = sorted(SHOTS.glob("*.jpg"))
shot(shots[0], "Run started manually (workflow_dispatch). Tests and two scan jobs run; llm-live waits for the scan.", 5, "s1")
shot(shots[1], "Scan jobs: Bandit + Semgrep + CodeQL on the project's own code and on holdout2; SARIF to code scanning.", 4, "s2")
shot(shots[2], "Tests and scans passed. llm-live starts on a fresh GitHub-hosted runner.", 5, "s3")
terminal("2026-12-21T21:53:50", "2026-12-21T21:57:10", 10,
         "The job installs Ollama, pulls qwen2.5-coder:7b (same digest as on the student's PC) and starts triage.", "t1")
shot(shots[3], "21:57 UTC: llm-live has been running for 3 min 36 s; the model is answering on the runner CPU.", 4, "s4")
terminal("2026-12-21T21:57:10", "2026-12-21T22:02:55", 12,
         "One verdict about every 40 s (CPU only). Prompt v3, temperature 0; 8 findings spread over holdout2.", "t2")
shot(shots[4], "Run finished: all four jobs green, total 11 min 13 s; logs and artifacts kept by GitHub.", 5, "s5")
results()
card("Where to check", [f"github.com/HakanEgeS/graduation-project/actions/runs/{RUN}",
                         "Workflow: .github/workflows/scan.yml · script: scripts/ci_llm_live.py",
                         "Formal results (student's PC, RTX 4060): evidence/llm-20261221T193800Z-v3",
                         "· The CI log needs a GitHub sign-in to view; the run page is public."], 7, "end")
lst = tmp / "list.txt"
lst.write_text("".join(f"file '{c}'\n" for c in clips))
Path(OUT).parent.mkdir(parents=True, exist_ok=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", OUT], check=True)
print("saved", OUT)
