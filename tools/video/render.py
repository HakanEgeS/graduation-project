"""Render the Report #3 demo video (1920x1080, 30 fps, silent, burnt-in captions).
Terminal output is the unedited output of real runs recorded with rec.py; the LLM scene replays the
console.log recorded on the student's PC. Each scene -> its own mp4; joined with the concat demuxer."""
import json, os, subprocess, sys, textwrap
from PIL import Image, ImageDraw, ImageFont
from pygments import lex
from pygments.lexers import PythonLexer, JsonLexer, TextLexer
from pygments.token import Token

W, H, FPS = 1920, 1080, 30
REPO = "/home/claude/repo"
FD = "/usr/share/fonts/truetype/liberation/"
def F(n, s): return ImageFont.truetype(FD + n, s)
SANS, SANSB, MONO, MONOB = "LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationMono-Regular.ttf", "LiberationMono-Bold.ttf"
BG, PANEL, FG, DIM, ACC, OK, WARN, HL = "#1e1e1e", "#252526", "#d4d4d4", "#8a8a8a", "#4fa3ff", "#6fcf7f", "#f0a050", "#3a3420"
PROMPT = "~/graduation-project $ "
CAP_Y = 905

f_cap = F(SANS, 36); f_head = F(SANSB, 30); f_small = F(SANS, 24)


def wrap(text, width):
    out = []
    for l in text.split("\n"):
        out += textwrap.wrap(l, width, subsequent_indent="    ", break_long_words=True, replace_whitespace=False) or [""]
    return out


class Scene:
    def __init__(self, idx, title, dur, captions, badge=None):
        self.idx, self.title, self.dur, self.captions, self.badge = idx, title, dur, captions, badge

    def caption(self, t):
        for a, b, txt in self.captions:
            if a <= t < b:
                return txt
        return None

    def frame(self, t, body):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, W, 64], fill="#111111")
        if self.idx:
            d.text((36, 15), f"{self.idx}/9  ·  {self.title}", font=f_head, fill="#ffffff")
        d.text((W - 36, 20), "vulnreview · SE 401 Report #3 demo", font=f_small, fill=DIM, anchor="ra")
        body(im, d, t)
        b = self.badge(t) if callable(self.badge) else self.badge
        if b:
            tw = d.textlength(b, font=f_small)
            d.rounded_rectangle([W - 60 - tw, 80, W - 36, 118], 8, fill="#5a3a12")
            d.text((W - 48 - tw, 86), b, font=f_small, fill="#ffd9a8")
        c = self.caption(t)
        if c:
            lines = wrap(c, 78)[:2]
            d.rectangle([0, CAP_Y - 10, W, H], fill="#000000")
            y = CAP_Y + (12 if len(lines) == 1 else -6)
            for l in lines:
                d.text((W // 2, y + 28), l, font=f_cap, fill="#ffffff", anchor="mm")
                y += 52
        return im


def render(scene, body, key_fn, name):
    tmp, out = f"parts/{name}.tmp.mp4", f"parts/{name}.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                          "-pix_fmt", "yuv420p", "-r", str(FPS), tmp], stdin=subprocess.PIPE)
    last_key, last_bytes = None, None
    for i in range(int(scene.dur * FPS)):
        t = i / FPS
        key = (key_fn(t), scene.caption(t), scene.badge(t) if callable(scene.badge) else scene.badge)
        if key != last_key:
            last_bytes = scene.frame(t, body).tobytes()
            last_key = key
        p.stdin.write(last_bytes)
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, out)
    print("rendered", out, flush=True)


# ------------------------------------------------------------------ building blocks
def term_lines(events, t):
    """events: list of (time, kind, text): kind 'type' = typed command (25 chars/s), 'out' = output line,
    'clear'. Returns the visible lines and whether a cursor is shown."""
    lines = []
    for at, kind, text in events:
        if t < at:
            break
        if kind == "clear":
            lines = []
        elif kind == "type":
            n = min(len(text), int((t - at) * 28))
            lines.append(("cmd", PROMPT + text[:n]))
        elif kind == "out":
            lines.append(("out", text))
        elif kind == "prompt":
            lines.append(("cmd", PROMPT))
    return lines


def draw_term(im, d, lines, font_size=24, top=90, bottom=880, colorize=None):
    f = F(MONO, font_size)
    lh = int(font_size * 1.28)
    cw = f.getlength("M")
    maxc = int((W - 100) / cw)
    rows = []
    for kind, text in lines:
        for w in wrap(text, maxc):
            rows.append((kind, w))
    cap = (bottom - top) // lh
    rows = rows[-cap:]
    d.rectangle([30, top - 8, W - 30, bottom + 8], fill="#0c0c0c")
    y = top
    for kind, text in rows:
        col = FG
        if kind == "cmd":
            col = "#ffffff"
            if text.startswith(PROMPT):
                d.text((50, y), PROMPT, font=f, fill=OK)
                d.text((50 + f.getlength(PROMPT), y), text[len(PROMPT):], font=F(MONOB, font_size), fill="#ffffff")
                y += lh
                continue
        if colorize:
            col = colorize(text) or col
        d.text((50, y), text, font=f, fill=col)
        y += lh


TOKCOL = [(Token.Keyword, "#569cd6"), (Token.Name.Builtin, "#4ec9b0"), (Token.Name.Function, "#dcdcaa"),
          (Token.Literal.String, "#ce9178"), (Token.Literal.Number, "#b5cea8"), (Token.Comment, "#6a9955"),
          (Token.Name.Decorator, "#c586c0"), (Token.Name.Tag, "#9cdcfe"), (Token.Operator, "#d4d4d4")]


def tokcolor(tt):
    for base, c in TOKCOL:
        if tt in base:
            return c
    return FG


def draw_code(d, code, lexer, x, y, font_size=28, highlights=None, notes=None, first=1, title=None, width=None):
    f = F(MONO, font_size)
    lh = int(font_size * 1.4)
    lines = code.split("\n")
    w = width or (W - 2 * x)
    if title:
        d.rectangle([x, y, x + w, y + 44], fill="#2d2d30")
        d.text((x + 16, y + 8), title, font=F(SANS, 24), fill=FG)
        y += 52
    d.rectangle([x, y - 6, x + w, y + lh * len(lines) + 6], fill=PANEL)
    for i in range(len(lines)):
        n = first + i
        if highlights and n in highlights:
            d.rectangle([x, y + i * lh - 2, x + w, y + (i + 1) * lh - 2], fill=HL)
            d.rectangle([x, y + i * lh - 2, x + 6, y + (i + 1) * lh - 2], fill=WARN)
        d.text((x + 20, y + i * lh), f"{n:>3}", font=f, fill="#6e7681")
    cx, cy = x + 20 + f.getlength("0000"), y
    line = 0
    for tt, val in lex(code, lexer):
        for k, part in enumerate(val.split("\n")):
            if k:
                line += 1
                cx = x + 20 + f.getlength("0000")
            if part:
                d.text((cx, y + line * lh), part, font=f, fill=tokcolor(tt))
                cx += f.getlength(part)
    if notes:
        for n, txt in notes.items():
            yy = y + (n - first) * lh
            d.text((x + w - 20, yy), txt, font=F(SANSB, font_size - 4), fill=WARN, anchor="ra")
    return y + lh * len(lines)


def cmd_events(rec, start, speed=1.0, maxwait=None):
    """Typed command then its recorded output lines at their real times (scaled)."""
    ev = [(start, "type", rec["cmd"])]
    t0 = start + len(rec["cmd"]) / 28 + 0.6
    for at, line in rec["lines"]:
        ev.append((t0 + at * speed, "out", line))
    return ev, t0 + rec["total"] * speed


R = {k: json.load(open(f"c_{k}.json")) for k in ("gitlog", "ls", "pytest", "dry", "run")}
os.makedirs("parts", exist_ok=True)
only = sys.argv[1:]

# ------------------------------------------------------------------ S0 title
def s0():
    sc = Scene(0, "", 10, [])
    def body(im, d, t):
        d.text((W // 2, 250), "AI-Powered Vulnerability Detection", font=F(SANSB, 72), fill="#ffffff", anchor="mm")
        d.text((W // 2, 340), "and Secure Code Review System", font=F(SANSB, 72), fill="#ffffff", anchor="mm")
        d.text((W // 2, 450), "Demo – SE 401 Graduation Project, Progress Report #3", font=F(SANS, 40), fill=ACC, anchor="mm")
        d.text((W // 2, 540), "Hakan Ege Sarıçayır · 220706031 · Maltepe University, Software Engineering", font=F(SANS, 34), fill=FG, anchor="mm")
        d.text((W // 2, 595), "Supervisor: Prof. Dr. Asaf Varol", font=F(SANS, 34), fill=FG, anchor="mm")
        notes = ["Terminal scenes: real commands run in the project's Linux evaluation environment on 05.12.2026;",
                 "output unedited, long waits time-compressed (marked). LLM scene: replay of the log recorded on the",
                 "student's PC (RTX 4060, Ollama) on 04.12.2026. Repository: github.com/HakanEgeS/graduation-project"]
        for i, n in enumerate(notes):
            d.text((W // 2, 760 + i * 40), n, font=F(SANS, 28), fill=DIM, anchor="mm")
    render(sc, body, lambda t: 0, "s0")

# ------------------------------------------------------------------ S1 repository
def s1():
    ev1, end1 = cmd_events(R["gitlog"], 0.8)
    ev = ev1 + [(14.0, "clear", "")]
    ev2, end2 = cmd_events(R["ls"], 14.3)
    ev += ev2 + [(end2 + 0.3, "prompt", "")]
    sc = Scene(1, "Repository and version control", 30, [
        (0.5, 10, "All work is version-controlled on GitHub (HakanEgeS/graduation-project). Each commit is one step of the project."),
        (10, 20, "vulnreview holds the pipeline, bench the labelled benchmark, and evidence the raw output of every evaluation run."),
        (20, 30, "Every command in this video was run from this repository (commit f03b9ea; the SAST run in scene 4 at 2faa3df)."),
    ])
    def body(im, d, t):
        draw_term(im, d, term_lines(ev, t), font_size=30)
    render(sc, body, lambda t: (len(term_lines(ev, t)), term_lines(ev, t)[-1][1] if term_lines(ev, t) else ""), "s1")

# ------------------------------------------------------------------ S2 benchmark
def s2():
    code = open(f"{REPO}/bench/holdout/vuln/h15_sqli_fstring_cross.py").read().rstrip("\n")
    lab = [l for l in open(f"{REPO}/bench/holdout/labels_holdout.csv").read().splitlines()]
    row = [lab[0], next(l for l in lab if l.startswith("h15"))]
    sc = Scene(2, "Labelled benchmark: source-to-sink flow", 40, [
        (0.5, 13, "Each vulnerable case is labelled with its CWE, its sink line and, since this cycle, the whole flow from source to sink."),
        (13, 27, "Here the request parameter on line 9 is built into an SQL string on line 10 and executed on line 12 (CWE-89)."),
        (27, 40, "The 26-case held-out set was frozen in Git (commit 3fefab1) before any tool was run on it."),
    ])
    def body(im, d, t):
        hl = set()
        notes = {}
        if t >= 13: hl, notes = {9}, {9: "source: request data"}
        if t >= 17: hl, notes = {9, 10}, {9: "source: request data", 10: "SQL string built"}
        if t >= 21: hl, notes = {9, 10, 12}, {9: "source: request data", 10: "SQL string built", 12: "sink: executed"}
        yb = draw_code(d, code, PythonLexer(), 60, 92, font_size=27, highlights=hl, notes=notes,
                       title="bench/holdout/vuln/h15_sqli_fstring_cross.py")
        if t >= 6:
            draw_code(d, "\n".join(row), TextLexer(), 60, yb + 30, font_size=23, title="bench/holdout/labels_holdout.csv (header + row h15)")
    def key(t):
        return (t >= 6, t >= 13, t >= 17, t >= 21)
    render(sc, body, key, "s2")

# ------------------------------------------------------------------ S3 tests
def s3():
    ev, end = cmd_events(R["pytest"], 0.8, speed=0.6)
    ev += [(end + 0.3, "prompt", "")]
    sc = Scene(3, "Unit tests", 20, [
        (0.5, 20, "26 unit tests cover CWE matching, merging, scoring, the CWE corrections and the privacy guard of the LLM layer."),
    ])
    def body(im, d, t):
        def col(x): return OK if "passed" in x else None
        draw_term(im, d, term_lines(ev, t), font_size=30, colorize=col)
    render(sc, body, lambda t: (len(term_lines(ev, t)), term_lines(ev, t)[-1][1] if term_lines(ev, t) else ""), "s3")

# ------------------------------------------------------------------ S4 SAST run
def s4():
    rec = R["run"]
    speed = 0.3
    ev, end = cmd_events(rec, 0.8, speed=speed)
    ev += [(end + 0.3, "prompt", "")]
    sc = Scene(4, "SAST evaluation run (Bandit + Semgrep + CodeQL)", 72, [
        (0.5, 14, "One command runs Bandit, Semgrep and CodeQL on the held-out set and logs every raw output, command and hash."),
        (14, 30, "Together the three engines find 15 of the 17 vulnerable cases: recall 0.882, 95 % interval 0.66 to 0.97."),
        (30, 46, "Counting any labelled flow line, 24 of 28 findings are correct: precision 0.857, up from 0.571 at sink level."),
        (46, 59, "The CWE correction table fixes wrong tool CWEs; here Bandit's incorrect CWE is removed (1 -> 0)."),
        (59, 72, "The merged findings pass the official SARIF 2.1.0 schema, and all 46 evidence files are hashed."),
    ], badge=lambda t: "time compressed ×3.3" if 1.5 < t < end else None)
    def col(x):
        if x.startswith("union") or "union(" in x[:8]: return "#ffffff"
        if "PASS" in x: return OK
        if x.startswith("==="): return ACC
        if x.startswith("ENGINE"): return DIM
        return None
    def body(im, d, t):
        draw_term(im, d, term_lines(ev, t), font_size=22, colorize=col)
    render(sc, body, lambda t: (len(term_lines(ev, t)), term_lines(ev, t)[-1][1] if term_lines(ev, t) else ""), "s4")

# ------------------------------------------------------------------ S5 SARIF
def s5():
    s = json.load(open("/tmp/demo_run/results/merged-holdout.sarif"))
    res = next(r for r in s["runs"][0]["results"] if "h15" in r["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
               and r["locations"][0]["physicalLocation"]["region"]["startLine"] == 12)
    lines = ["{"]
    keys = list(res)
    for i, k in enumerate(keys):
        l = f'  "{k}": ' + json.dumps(res[k], separators=(", ", ": ")) + ("," if i < len(keys) - 1 else "")
        lines += textwrap.wrap(l, 112, subsequent_indent="      ")
    lines.append("}")
    code = "\n".join(lines)
    sc = Scene(5, "SARIF 2.1.0 output", 26, [
        (0.5, 13, "Findings are exported as SARIF 2.1.0, the format that GitHub code scanning and IDE viewers read."),
        (13, 26, "This merged result for line 12 keeps its CWE, the engines that reported it and their rule IDs."),
    ])
    def body(im, d, t):
        draw_code(d, code, JsonLexer(), 60, 100, font_size=23, title="results/merged-holdout.sarif – one merged result (h15, line 12)")
    render(sc, body, lambda t: 0, "s5")

# ------------------------------------------------------------------ S6 privacy dry-run
def s6():
    rec = R["dry"]
    ev, end = cmd_events(rec, 0.8)
    ev += [(end + 0.3, "prompt", "")]
    pr = next(json.loads(l) for l in open(f"{REPO}/demo-dryrun.jsonl") if json.loads(l)["redactions"])
    prompt = pr["user_prompt"].rstrip("\n")
    sc = Scene(6, "Privacy guard: what would be sent to a model", 36, [
        (0.5, 11, "A dry-run writes the exact prompts that would be sent, without calling any model."),
        (11, 22, "Only ±8 lines around the finding are sent, and secret-looking strings are replaced, in the code and in the tool messages."),
        (22, 36, "Tool messages were added to the redaction on 05.12.2026 after a gap was found; the experiments used only a local model, so no code left the computer."),
    ])
    def body(im, d, t):
        draw_term(im, d, term_lines(ev, t), font_size=24, bottom=300)
        if t >= 8:
            pl = prompt.split("\n")
            hl = {i + 1 for i, l in enumerate(pl) if "REDACTED" in l}
            draw_code(d, "\n".join(pl), TextLexer(), 60, 340, font_size=22, highlights=hl if t >= 11 else None,
                      title="demo-dryrun.jsonl – user_prompt of the record with a redaction (dev v04)")
    render(sc, body, lambda t: (len(term_lines(ev, t)), term_lines(ev, t)[-1][1] if term_lines(ev, t) else "", t >= 8, t >= 11), "s6")

# ------------------------------------------------------------------ S7 LLM replay
def s7():
    con = [l.rstrip("\r\n") for l in open(f"{REPO}/evidence/llm-20261204T175956Z-v2/console.log", encoding="utf-8")]
    head = [l for l in con[1:7]]
    i0 = next(i for i, l in enumerate(con) if l.startswith(">>> holdout_v2_t0_s42"))
    i1 = next(i for i, l in enumerate(con) if l.startswith("OK  holdout_v2_t0_s42"))
    body_lines = con[i0:i1 + 1]
    ev = [(0.5 + i * 0.15, "out", l) for i, l in enumerate(head)]
    t = 2.5
    for l in body_lines:
        ev.append((t, "out", l))
        t += 0.75
    end = t
    sc = Scene(7, "Local LLM triage (replay of the recorded run)", 58, [
        (0.5, 12, "Replay of the log recorded on the student's PC: Qwen2.5-Coder 7B through Ollama on an RTX 4060; every prompt and raw answer is logged."),
        (12, 26, "Even on the safe file h25, where the input is escaped before use, the model answered true_positive."),
        (26, 42, "On the two import-only lines (h04 line 1, h11 line 1) it answered false_positive but broke the answer format: INVALID, so the finding was kept."),
        (42, 58, "Prompts, raw answers, model digest, parameters and hashes are in evidence/llm-20261204T175956Z-v2 in the repository."),
    ], badge=lambda t: "replay of console.log, 04.12.2026 · time compressed ×5" if t < end + 1 else "evidence/llm-20261204T175956Z-v2/console.log")
    def col(x):
        if "INVALID" in x: return WARN
        if x.startswith("OK"): return OK
        if x.startswith(">>>"): return ACC
        if "h25_escaped" in x: return "#ffffff"
        return None
    def body(im, d, tt):
        draw_term(im, d, term_lines(ev, tt), font_size=21, colorize=col)
    render(sc, body, lambda tt: (len(term_lines(ev, tt)),), "s7")

# ------------------------------------------------------------------ S8 results
def s8():
    fig = Image.open("/home/claude/gp3/fig/fig5_triage_fp.png").convert("RGB")
    fig.thumbnail((1500, 760))
    bullets = [("O3 target (≥ 50 % fewer false positives, ≤ 5 pp recall loss):", "not met – 0 % with both prompts (pre-registered)."),
               ("Exploratory lenient reading of prompt v2:", "2 of 4 removed – the same two a one-line non-LLM rule removes."),
               ("Fixes proposed by the model:", "18 of 24 compile, remove the finding and add none (target 80 %)."),
               ("Evidence:", "592 logged model calls; every input and output hashed in the repository.")]
    sc = Scene(8, "Results of the LLM experiments", 46, [
        (0.5, 12, "With both prompts no false alarm was removed under the pre-registered rule: the O3 target was not met."),
        (12, 24, "Read leniently, prompt v2 removes 2 of 4 – exactly the two that a one-line rule without any model removes."),
        (24, 35, "Fixes passed the compile and re-scan checks in 18 of 24 cases, below the 80 % target."),
        (35, 46, "These results are reported as they are; the next cycle tests a new held-out set and a larger model."),
    ])
    def body(im, d, t):
        if t < 24:
            box = Image.new("RGB", (fig.width + 40, fig.height + 40), "#ffffff")
            box.paste(fig, (20, 20))
            im.paste(box, ((W - box.width) // 2, 100))
        else:
            y = 160
            for a, b in bullets:
                d.text((120, y), a, font=F(SANSB, 38), fill="#ffffff")
                d.text((160, y + 54), b, font=F(SANS, 38), fill=WARN if "not met" in b or "target" in b else FG)
                y += 160
    render(sc, body, lambda t: t < 24, "s8")

# ------------------------------------------------------------------ S9 closing
def s9():
    sc = Scene(9, "Next steps", 12, [(0.5, 12, "Thank you for watching.")])
    def body(im, d, t):
        d.text((W // 2, 200), "Next cycle (Report #4, 29.12.2026)", font=F(SANSB, 52), fill="#ffffff", anchor="mm")
        for i, l in enumerate(["New frozen held-out set with more false alarms",
                               "Pre-registered triage v3 and a larger-model comparison",
                               "GitHub Actions workflow with SARIF upload"]):
            d.text((W // 2, 330 + i * 80), "•  " + l, font=F(SANS, 42), fill=FG, anchor="mm")
        d.text((W // 2, 700), "Hakan Ege Sarıçayır · 220706031 · github.com/HakanEgeS/graduation-project", font=F(SANS, 32), fill=DIM, anchor="mm")
    render(sc, body, lambda t: 0, "s9")


ALL = {"s0": s0, "s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5, "s6": s6, "s7": s7, "s8": s8, "s9": s9}
for k, fn in ALL.items():
    if not only or k in only:
        fn()
