"""Create a semantics-preserving copy of a benchmark split with neutral identifiers.

Every function name, parameter and assigned variable defined in a case file is renamed
(functions -> f1, f2, ...; other names -> v1, v2, ...). Imported names, attributes, builtins,
keyword-argument names, dunder names and string contents are left alone. Renaming works on
tokens, so every line keeps its number and the labelled lines stay valid.

Used for the LLM stability test (docs/llm_protocol.md): the model should give the same verdict
for a finding whether or not the identifiers hint at the weakness (e.g. 'hash_password').

  python scripts/make_renamed_variants.py bench/holdout bench/holdout_renamed
"""
import argparse
import ast
import builtins
import csv
import io
import keyword
import tokenize
from pathlib import Path


def rename_map(src: str) -> dict[str, str]:
    tree = ast.parse(src)
    imported, funcs, names = set(), [], []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                imported.add((a.asname or a.name).split(".")[0])
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append(node.name)
            for arg in node.args.args + node.args.kwonlyargs:
                names.append(arg.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.append(node.id)
        elif isinstance(node, ast.arg):
            names.append(node.arg)
    skip = imported | set(dir(builtins)) | set(keyword.kwlist)
    out: dict[str, str] = {}
    for n in funcs:
        if n not in skip and not n.startswith("__") and n not in out:
            out[n] = f"f{sum(v.startswith('f') for v in out.values()) + 1}"
    for n in names:
        if n not in skip and not n.startswith("__") and n not in out and n != "_":
            out[n] = f"v{sum(v.startswith('v') for v in out.values()) + 1}"
    return out


def rename(src: str) -> str:
    mapping = rename_map(src)
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    out, depth = [], 0
    for i, t in enumerate(toks):
        s = t.string
        if t.type == tokenize.OP:
            depth += s in "([{"
            depth -= s in ")]}"
        if t.type == tokenize.NAME and s in mapping:
            prev = next((p for p in reversed(toks[:i]) if p.type not in (tokenize.NL, tokenize.COMMENT)), None)
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            is_attr = prev is not None and prev.string == "."
            is_kwarg = depth > 0 and nxt is not None and nxt.string == "=" and prev is not None and prev.string in "(,"
            if not is_attr and not is_kwarg:
                t = t._replace(string=mapping[s])
        out.append(t)
    return tokenize.untokenize(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    a = ap.parse_args()
    split, new = a.src.name, a.dst.name
    for f in sorted(a.src.rglob("*.py")):
        code = f.read_text()
        renamed = rename(code)
        ast.parse(renamed)
        assert len(renamed.splitlines()) == len(code.splitlines()), f
        dst = a.dst / f.relative_to(a.src)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(renamed)
    lab = next(a.src.glob("labels_*.csv"))
    rows = list(csv.DictReader(lab.open(newline="")))
    for r in rows:
        r["path"] = r["path"].replace(f"{split}/", f"{new}/", 1)
    with (a.dst / f"labels_{new}.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} cases renamed into {a.dst}")


if __name__ == "__main__":
    main()
