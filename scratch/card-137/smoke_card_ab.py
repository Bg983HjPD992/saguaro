#!/usr/bin/env python3
"""scratch/card-137/smoke_card_ab.py - the CPU-only smoke of card_ab.py's pure halves (the burst-edit
precedent: the parsers, the grader, the corpus sizing - no server, no engine, no GPU, nothing started).

    /opt/llm/saguaro/.venv/bin/python scratch/card-137/smoke_card_ab.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import card_ab
import corpus

LINE_PLAIN = ("saguaro serve: prompt 2048 tokens = 0 reused + 2048 read in 2100 ms (975.2 tok/s), "
              "256 generated in 3300 ms (77.6 tok/s), drafts accepted 210 of 256, 3 checkpoints")
LINE_CANCELLED = LINE_PLAIN + " (cancelled)"
LINE_MOVED = ("saguaro serve: prompt 4096 tokens = 1024 reused + 3072 of 3072 read in 3100 ms (990.9 tok/s), "
              "128 generated in 1600 ms (80.0 tok/s) (the first token only: batch slot 1 writes the rest), "
              "drafts accepted 100 of 128, 1 checkpoints")
LINE_BATCH = ("saguaro batch: slot 1's answer done (stop): 256 generated in 3200.5 ms (80.0 tok/s), "
              "drafts accepted 200 of 256")
LINE_JUNK = "some unrelated engine line"


def check_parsers():
    r = card_ab.parse_serve_line(LINE_PLAIN)
    assert r and r["generated"] == 256 and r["decode_tok_s"] == 77.6 and r["prompt"] == 2048 \
        and r["reused"] == 0 and r["read_tok_s"] == 975.2 and r["accepted"] == 210 and not r["cancelled"], r
    r = card_ab.parse_serve_line(LINE_CANCELLED)
    assert r and r["cancelled"], r
    r = card_ab.parse_serve_line(LINE_MOVED)
    assert r and r["reused"] == 1024 and r["moved"] is True, r
    r = card_ab.parse_batch_line(LINE_BATCH)
    assert r and r["generated"] == 256 and r["decode_tok_s"] == 80.0 and r["accepted"] == 200 \
        and not r["cancelled"], r
    r = card_ab.parse_batch_line(LINE_BATCH.replace("(stop)", "(length)"))
    assert r and r["cancelled"], r
    assert card_ab.parse_serve_line(LINE_JUNK) is None
    assert card_ab.parse_batch_line(LINE_JUNK) is None
    runs = card_ab.parse_run("\n".join([LINE_PLAIN, LINE_JUNK, LINE_BATCH, LINE_CANCELLED]))
    assert len(runs) == 3, runs


def check_arg_tools():
    args = ["--max-context", "32768", "--spec", "6", "--max-context", "65536"]
    assert card_ab.arg_value(args, "--max-context") == "65536"      # last occurrence wins (the engine's parse)
    assert card_ab.arg_value(args, "--zz") is None
    assert card_ab.max_context({"args": args}) == 65536
    assert card_ab.max_context({"args": []}, default=32768) == 32768
    assert card_ab.arg_value(["--ctx", "-x"], "--ctx") is None      # a bare flag at the end carries none


def _res(case, text="hello", finish="stop", **kw):
    d = {"case": case, "text": text, "finish": finish, "wall_s": 1.0}
    d.update(kw)
    return d


def _run(results_by_case, runs=None, splice=0):
    return {"results": results_by_case, "runs": runs or [], "splice_lines": splice, "wall_s": 10.0}


def check_grade():
    port = "df2-qwen4"
    arms = ["df2-off", "df2-on"]
    runs = [{"generated": 256, "decode_ms": 3300, "decode_tok_s": 77.6, "prompt": 2048, "reused": 0,
             "read_ms": 2100, "read_tok_s": 975.2, "accepted": 210, "offered": 256, "cancelled": False}]
    # identical answers -> PASS
    results = {a: [_run({"solo": _res("solo"), "edit": {"case": "edit",
                                                        "texts": [{"name": "doc_edit", "text": "x"}],
                                                        "finishes": ["stop"]}}, runs=runs)] for a in arms}
    ok, line = card_ab.grade(port, results, 1, arms, arms[0])
    assert ok, line
    assert "byte-identical" in line, line
    # a differing answer on an exact arm -> FAIL, naming the arm and the case
    bad = json.loads(json.dumps(results))
    bad["df2-on"][0]["results"]["solo"]["text"] = "different"
    ok, line = card_ab.grade(port, bad, 1, arms, arms[0])
    assert not ok and "df2-on" in line and "solo" in line, line
    # a non-exact arm may differ (the base is never gated; an arm marked exact=false is not gated either)
    mix = {a: [_run({"solo": _res("solo", text="same")}, runs=runs)] for a in arms}
    mix["df2-on"][0]["results"]["solo"]["text"] = "other"
    ok, line = card_ab.grade(port, mix, 1, arms, "df2-on")     # base = the exact arm's slot: off is not gated
    assert ok, line
    # an unfinished edit entry -> FAIL
    unf = {a: [_run({"edit": {"case": "edit", "texts": [{"name": "doc_edit", "text": "x"}],
                              "finishes": ["length"]}}, runs=runs)] for a in arms}
    ok, line = card_ab.grade(port, unf, 1, arms, arms[0])
    assert not ok and "doc_edit" in line, line
    # an empty solo answer -> FAIL (not answered)
    empt = {a: [_run({"solo": _res("solo", text="")}, runs=runs)] for a in arms}
    ok, line = card_ab.grade(port, empt, 1, arms, arms[0])
    assert not ok and "solo" in line, line
    # the speed table renders the deltas
    assert "vs df2-off" in line or "decode tok/s" in line


def check_corpus_sizing():
    t = corpus.read_text(30000)
    assert t.count("\n") > 2000                    # ~12 tokens a sentence: thousands of lines
    assert corpus.read_text(30000) == t            # deterministic
    assert len(corpus.read_text(100000)) > len(t)
    m = corpus.read_messages(30000)
    assert m and m[-1]["role"] == "user" and "30000" not in m[-1]["content"][:50]
    solo = corpus.solo_messages()
    assert solo[0]["role"] == "system" and solo[-1]["role"] == "user"
    a, b = corpus.two_chat_messages(1), corpus.two_chat_messages(2)
    assert a != b and a[0]["role"] == "system"
    ret = corpus.returning_messages()
    assert ret and corpus.RETURNING_FOLLOWUP


def check_case_texts():
    r = _run({"solo": _res("solo"), "two_chats": {"case": "two_chats", "texts": ["a", "b"], "finishes":
                                                  ["stop", "stop"], "wall_s": 1.0},
              "edit": {"case": "edit", "texts": [{"name": "n", "text": "t"}], "finishes": ["stop"]}})
    assert card_ab._case_texts(r, "solo") == ["hello"]
    assert card_ab._case_texts(r, "two_chats") == ["a", "b"]
    assert card_ab._case_texts(r, "edit") == ["t"]
    assert card_ab._case_texts(r, "read30k") == []


def main():
    check_parsers()
    check_arg_tools()
    check_grade()
    check_corpus_sizing()
    check_case_texts()
    print("SMOKE OK: the serve/batch line parsers (all four shapes + junk), arg_value/max_context, "
          "the grader (identity PASS/FAIL, non-exact arms ungated, unfinished + empty FAILs, the speed table), "
          "the corpus sizing, _case_texts - no server, no engine, no GPU, nothing started")
    return 0


if __name__ == "__main__":
    sys.exit(main())