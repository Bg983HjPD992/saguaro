#!/usr/bin/env python3
"""scratch/card-137/smoke_ckpt_soak.py - the CPU-only smoke of ckpt_reuse_ab.py's and
soak_solo_loop.py's pure halves (no server, no engine, no GPU, nothing started)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ckpt_reuse_ab
import soak_solo_loop
import agent_replay


def check_events():
    serve = ("saved 120000 tokens after its turn (117.7 MB)\n"
             "dropped the turn save for conv 3\n"
             "restore used the live checkpoint (ckpt_use)\n")
    engine = "session: turn save (118 MB) dropped: budget\nother line\n"
    ev = ckpt_reuse_ab.count_events(serve, engine)
    assert ev["turn_saved"] == 1, ev
    assert ev["turn_dropped"] == 2, ev          # the serve line + the folder's say line
    assert ev["ckpt_use"] == 1, ev


def check_folder_bytes(tmp: Path):
    (tmp / "a").mkdir(parents=True)
    (tmp / "a" / "f1").write_bytes(b"x" * 100)
    (tmp / "a" / "f2").write_bytes(b"y" * 50)
    assert ckpt_reuse_ab.folder_bytes(tmp) == 150
    assert ckpt_reuse_ab.folder_bytes(tmp / "nosuch") == 0


def check_tree_pids():
    pids = ckpt_reuse_ab.tree_pids(1)          # init/systemd roots the tree; this host has one
    assert 1 in pids and pids[0] == 1
    total, readable = ckpt_reuse_ab.tree_write_bytes(1)
    assert total >= 0 and isinstance(readable, list)


def check_start_proof():
    cfg = {"args": ["--mtp", "--batch", "1"]}
    p = soak_solo_loop.start_proof("INFO batch_slots=1 slot_drafts=1\n", "server line\n", cfg)
    assert p == {"batch_slots_1": True, "slot_drafts_1": True, "no_one_at_a_time_warning": True}, p
    p = soak_solo_loop.start_proof("INFO batch_slots=2\n", "the engine runs one at a time\n", cfg)
    assert p["batch_slots_1"] is False and p["no_one_at_a_time_warning"] is False, p
    p = soak_solo_loop.start_proof("INFO batch_slots=1\n", "x\n", {"args": []})   # no --mtp: slot_drafts N/A
    assert p["slot_drafts_1"] is None, p


def check_replay_helpers():
    f = agent_replay._filler(3, 1, 1500, 7)
    assert f == agent_replay._filler(3, 1, 1500, 7)          # the same seed, the same traffic
    assert f != agent_replay._filler(3, 1, 1500, 8)
    assert f.startswith("Turn 2 update:")
    agg = agent_replay._agg([1.0, 2.0, 3.0, 4.0])
    assert agg["n"] == 4 and agg["p50"] == 2.5 or agg["p50"] in (2.0, 3.0), agg
    assert agent_replay._agg([])["n"] == 0


def main():
    import tempfile
    check_events()
    with tempfile.TemporaryDirectory() as d:
        check_folder_bytes(Path(d))
    check_tree_pids()
    check_start_proof()
    check_replay_helpers()
    print("SMOKE OK: the session-event counts, the folder bytes, the process tree's write bytes, "
          "the start proof (batch_slots / slot_drafts / the one-at-a-time warning), the replay's determinism "
          "and aggregates - no server, no engine, no GPU, nothing started")
    return 0


if __name__ == "__main__":
    sys.exit(main())
