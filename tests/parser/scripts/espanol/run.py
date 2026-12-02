#!/usr/bin/env python3
"""Differential runner for the Spanish fixture (tests/espanol.dsf).

    python tests/parser/scripts/espanol/run.py [--out DIR] [--port N] [--nex PATH]

Compiles the fixture as Spanish (language ES) for both legs, plays
run.json on jDAAD and on NextDAAD (CSpect), and compares them turn by turn.

NextDAAD follows Uto's PCDAAD 1.14. jDAAD departs from PCDAAD on five
points, so these turns are EXPECTED to differ and are checked against
PCDAAD's result instead (NextDAAD's text must contain every string, and
its flags may differ only on the ones ALLOWED names for that turn):
  11  ROMPELO with flag 53 = 4: verb 241 gets no pronoun. jDAAD tests
      flag 53 against 0x40 (jdaad.js:631) and adds one.
  14  HABLA with flag 53 = 0: PCDAAD adds the pronoun (no stripped-verb
      check, parser.pas:543-566). jDAAD's HABLA guard (jdaad.js:1495-1503)
      does not.
  16, 17  NOMBRES / LISTA: '@' capitalises the replaced article in PCDAAD
      (messages.pas:104-106). jDAAD compares the still-encoded byte with
      '@' (jdaad.js:1649), so it never capitalises.
  18  LARGO: the substituted "la caja" sits at the 80-column edge; jDAAD's
      page has another width, so the wrap differs.
  19  METE: PUTIN's message spacing differs (manual, Porting), and jDAAD's
      setReferencedObject writes flags 34/35 (jdaad.js:741); PCDAAD and
      NextDAAD leave them.
Every other finding fails the run, except a state-only one whose flag
differences are all object 2's flags 25-27 and 39-40: NextDAAD writes
them (manual, Porting: "Flags 25-27 and 39-40 are not free"), jDAAD does
not.

Nothing this produces should ever be committed.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARSER_DIR = HERE.parent.parent
ROOT = PARSER_DIR.parent.parent
sys.path.insert(0, str(PARSER_DIR))

import compare  # noqa: E402
import nleg  # noqa: E402
import prepare  # noqa: E402
import report  # noqa: E402
import symbols  # noqa: E402

DSF = ROOT / "tests" / "espanol.dsf"
SCRIPT = HERE / "run.json"
OBJ2_FLAGS = {25, 26, 27, 39, 40}
ALLOWED = {11: {34}, 14: {34}, 16: set(), 17: set(), 18: set(), 19: {34, 35}}
EXPECTED = {
    11: ["N1=255"],
    14: ["N1=50"],
    16: ["[el palo|El palo]", "[la caja|La caja]", "[los guantes|Los guantes]",
         "[las llaves|Las llaves]", "[el Libro|El Libro]", "[la piedra|La piedra]"],
    17: ["[linterna|linterna]", "[licornio|Licornio]", "[la farola|La farola]",
         "[the bag|the bag]", "[lA ROCA|LA ROCA]", "[l|L]"],
    18: ["la caja fin"],
    19: ["He metido el palo en la caja."],
}


def spanish(ddb):
    return len(ddb) > 1 and (ddb[1] & 1) == 1


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--port", type=int, default=None,
                    help="CSpect MCP port for the Next leg (default: the first free one)")
    ap.add_argument("--nex", default=str(ROOT / "build" / "nextdaad.nex"))
    args = ap.parse_args(argv)

    out = Path(args.out) if args.out else (PARSER_DIR / "work" / "espanol")
    out.mkdir(parents=True, exist_ok=True)
    built = prepare.prepare_from_dsf(DSF, out, lang="ES")
    for name in ("next.ddb", "html.DDB"):
        if not spanish((out / name).read_bytes()):
            print("%s: not compiled as Spanish" % name)
            return 2
    print("prepared espanol.dsf as Spanish (html v%d, next v%d)"
          % (built["header"]["html"]["version"], built["header"]["next"]["version"]))

    jsonl_ref = out / "jdaad.jsonl"
    jsonl_nd = out / "next.jsonl"
    res = subprocess.run(["node", str(PARSER_DIR / "jleg.js"), str(out), str(SCRIPT),
                          str(jsonl_ref)], capture_output=True, text=True)
    if res.returncode != 0:
        raise SystemExit("jDAAD leg failed:\n%s" % res.stderr)
    nleg.play(out, SCRIPT, jsonl_nd, args.nex, port=args.port)

    ref = compare.load_jsonl(jsonl_ref)
    nd = compare.load_jsonl(jsonl_nd)
    result = compare.compare_runs(ref, nd)
    condacts = symbols.load_condacts(ROOT / "src" / "engine.asm")
    dsf_text = Path(built["dsf"]).read_text(encoding="utf-8", errors="replace")
    commands = json.loads(SCRIPT.read_text(encoding="utf-8"))
    findings = report.build_findings(result["divergences"], condacts, dsf_text,
                                     commands=commands, nd_turns=nd)
    report.write_report(findings, out / "report.md", out / "findings.json")
    print("%d turn(s) compared, %d finding(s) -> %s"
          % (result["turns_compared"], len(findings), out / "findings.json"))

    ok = True
    # whitespace collapsed: a wrap may fall inside the expected string
    nd_text = {t["turn"]: " ".join(t["text"].split()) for t in nd}
    for turn, wants in sorted(EXPECTED.items()):
        missing = [w for w in wants if w not in nd_text.get(turn, "")]
        if missing:
            print("turn %d: MISSING %s" % (turn, ", ".join('"%s"' % w for w in missing)))
            ok = False
        else:
            print("turn %d: ok" % turn)
    for f in findings:
        if (f["turn"] not in EXPECTED and f["class"] == "state-only" and not f["objloc_diffs"]
                and all(d["flag"] in OBJ2_FLAGS for d in f["flag_diffs"])):
            print("turn %d: object 2 flags only (settled)" % f["turn"])
            continue
        if f["turn"] not in EXPECTED:
            print("turn %d: unexpected finding (%s) %r" % (f["turn"], f["class"], f["command"]))
            ok = False
            continue
        extra = sorted(d["flag"] for d in f["flag_diffs"]
                       if d["flag"] not in ALLOWED[f["turn"]] | OBJ2_FLAGS)
        if extra or f["objloc_diffs"]:
            print("turn %d: unexpected state difference, flags %s, objects %s"
                  % (f["turn"], extra, f["objloc_diffs"]))
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
