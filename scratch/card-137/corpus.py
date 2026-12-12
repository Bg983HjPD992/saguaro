#!/usr/bin/env python3
"""scratch/card-137/corpus.py - the card-137 batch's deterministic corpora (the plan's cases: solo + 2 chats
decode, 30K and 100K reads, a returning turn, an edit/rewrite turn).

Everything is seeded, so every box builds the same prompts and the same edit set (the burst_edit_ab.py starter
corpus, whose filler pool and six entries are carried here unchanged - the house shape: a re-run reproduces the
corpus byte for byte).  The read prompts are sized by sentence count here and calibrated by the RUNNER against
the server's own /tokenize (cardrun.tokenize_count), so the token figures are the server's, not an estimate.

    python3 scratch/card-137/corpus.py --make-edit scratch/card-137/corpus-edit.jsonl   # the six edit entries
    python3 scratch/card-137/corpus.py --read 30000 --seed 7                            # one 30K read's text
    python3 scratch/card-137/corpus.py --selftest                                       # determinism + shapes

stdlib only.  No GPU, no server, no engine."""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

# the filler pool: burst_edit_ab.py's, carried unchanged (the same sentences the house starter corpus shuffles)
FILLER_POOL = [
    "The pipeline stages each chunk through the prompt path before the decode loop continues.",
    "Every routed expert is grouped by layer, and the resident ones are read from the card's cache.",
    "The conversation state carries the recurrence, the convolution history and the pooled keys.",
    "A parked session keeps its place in memory and comes back without a fresh read.",
    "The verify window checks the drafts against the live state before anything is committed.",
    "Lookup drafts come from the request's own history, where the text repeats an earlier stretch.",
    "The commit graph advances the sequence state by exactly the rows the window kept.",
    "Batch slots decode together, one token each per window, with their own sessions.",
    "The expert cache lends its top slots to the prompt path and refills them after the read.",
    "Throughput on these cards is power-capped, so a faster kernel can measure flat there.",
]

SEED = 20261206


def filler_sentences(n_sentences: int, seed: int = SEED) -> str:
    """n_sentences numbered filler lines, a seeded shuffle of the pool (burst_edit_ab.py's shape)."""
    rng = random.Random(seed)
    return "\n".join(f"{i + 1:05d}. {rng.choice(FILLER_POOL)}" for i in range(n_sentences))


def read_text(target_tokens: int, seed: int = SEED, scale: float = 1.0) -> str:
    """A filler text aimed at `target_tokens` (the runner measures the real count with /tokenize and re-calls
    with the corrected scale).  ~12 tokens a sentence, the pool's own measure."""
    n = max(1, int(target_tokens / 12.0 * scale))
    return filler_sentences(n, seed)


# ------------------------------------------------------------------------------------------- the edit set
# The burst-edit starter set (REPORT-burst-edit step 3 / docs/design/burst-edit.md 4), carried unchanged:
# each entry's history carries the file text verbatim and then asks for the edit, so the re-emit is the
# lookup's long run and the burst.
DOC = """# Deploy runbook

## Start
1. Load the model pack and verify the checksums.
2. Start the server on the configured port.
3. Wait for the ready line before sending traffic.

## Stop
1. Drain in-flight requests.
2. Send the stop signal and wait for the engine to exit.
3. Archive the session folder.

## Troubleshooting
- If the model does not load, check the expert cache size first.
- If reads are slow, check whether the experts are spilling to RAM.
"""

YAML = """server:
  host: 0.0.0.0
  port: 8080
engine:
  spec: 3
  suffix_draft: 3
  prefill_chunk: auto
  expert_cache_mib: 20480
logging:
  level: info
  file: var/engine.log
"""

PROSE = """The history of the cache is a history of trade-offs. Early systems kept everything they could and
paged the rest; the card era made the opposite choice possible, because a byte on the card is worth a thousand
bytes across the bus. What survived is the middle: keep the hot experts resident, stream the cold ones, and let
the scheduler lie about which is which until the first miss tells the truth. Every generation since has refined
the same three moves - pin, stream, evict - in different orders, and the arguments are never really about
memory. They are about what the next request will need.
"""

TEMPLATE = """{
  "service": "{{name}}",
  "replicas": {{replicas}},
  "port": {{port}},
  "healthcheck": "/health",
  "resources": {"cpu": "{{cpu}}", "mem": "{{mem}}"}
}
"""


def make_entries() -> list:
    """The six starter edit entries as (name, messages, max_new) (burst_edit_ab.py's make_entries, carried)."""
    return [
        ("doc_edit", [
            {"role": "user", "content": "Here is our deploy runbook, verbatim:\n\n" + DOC},
            {"role": "assistant", "content": "Got it - I have the runbook."},
            {"role": "user", "content": "Add a step 4 to Start: 'Run the smoke check.' Then rewrite the whole "
                                        "file with the change applied, nothing else touched."}], 768),
        ("yaml_edit", [
            {"role": "user", "content": "Here is our server config, verbatim:\n\n" + YAML},
            {"role": "assistant", "content": "Got it - I have the config."},
            {"role": "user", "content": "Change spec to 4 and port to 9090. Rewrite the whole file with the "
                                        "changes applied, nothing else touched."}], 512),
        ("prose_redline", [
            {"role": "user", "content": "Here is a paragraph, verbatim:\n\n" + PROSE},
            {"role": "assistant", "content": "Got it - I have the paragraph."},
            {"role": "user", "content": "Replace 'a thousand bytes across the bus' with 'orders of magnitude "
                                        "across the bus', and 'the next request will need' with 'the next "
                                        "reader will need'. Reproduce the whole paragraph with those two "
                                        "changes, nothing else touched."}], 640),
        ("template_fill", [
            {"role": "user", "content": "Here is a deploy template, verbatim:\n\n" + TEMPLATE},
            {"role": "assistant", "content": "Got it - I have the template."},
            {"role": "user", "content": "Fill it for service 'gateway', 3 replicas, port 8080, cpu '2', mem "
                                        "'4Gi'. Return the filled template only."}], 384),
        ("edit_file_hunk", [
            {"role": "user", "content": "Here is a function, verbatim:\n\n" +
             "def scale(values, factor):\n    out = []\n    for v in values:\n        out.append(v * factor)\n"
             "    return out\n"},
            {"role": "assistant", "content": "Got it - I have the function."},
            {"role": "user", "content": "Change factor to a keyword-only argument with default 1. Show the "
                                        "whole function."}], 256),
        ("context_edit_32k", [
            {"role": "user", "content": "Here is a long operations log, then a short file at the end.\n\n"
             + filler_sentences(2600) + "\n\nAnd here is the file to edit:\n\n" + DOC},
            {"role": "assistant", "content": "Got it - I have the log and the file."},
            {"role": "user", "content": "In the runbook at the end, add a step 4 to Start: 'Run the smoke "
                                        "check.' Then rewrite the whole runbook with the change applied; the "
                                        "log needs no answer."}], 768),
    ]


def write_corpus(path: Path) -> int:
    """The edit corpus as JSONL (deterministic); returns the entry count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for name, messages, max_new in make_entries():
            fh.write(json.dumps({"name": name, "messages": messages, "max_new": max_new}) + "\n")
    return len(make_entries())


def load_corpus(path: Path) -> list:
    """A corpus file as [{"name", "messages", "max_new"}]; ValueError on a bad shape (burst_edit_ab's rules)."""
    entries = []
    for ln, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError as ex:
            raise ValueError(f"{path}:{ln}: not JSON ({ex})") from None
        if not isinstance(e.get("name"), str) or not e["name"]:
            raise ValueError(f"{path}:{ln}: no name")
        msgs = e.get("messages")
        if not isinstance(msgs, list) or not msgs or not all(
                isinstance(m, dict) and m.get("role") in ("user", "assistant", "system")
                and isinstance(m.get("content"), str) for m in msgs):
            raise ValueError(f"{path}:{ln}: messages must be a non-empty list of role/content dicts")
        mx = e.get("max_new", 512)
        if not isinstance(mx, int) or mx <= 0:
            raise ValueError(f"{path}:{ln}: max_new must be a positive integer")
        entries.append({"name": e["name"], "messages": msgs, "max_new": mx})
    if not entries:
        raise ValueError(f"{path}: the corpus is empty")
    return entries


# ------------------------------------------------------------------------------------------- the case prompts
def solo_messages(seed: int = SEED) -> list:
    """The solo-decode case's first turn: ~2K of filler and a question the answer can run on."""
    return [
        {"role": "system", "content": "You are a careful assistant. Answer plainly and completely."},
        {"role": "user", "content": "Here is a reference passage.\n\n" + read_text(1900, seed)
         + "\n\nIn one paragraph of about 200 words, summarise what the passage says about the cache and the "
           "verify window."},
    ]


def two_chat_messages(which: int, seed: int = SEED) -> list:
    """The 2-chats case's prompts: two DIFFERENT ~2K prompts (the --bench-parallel shape)."""
    return [
        {"role": "system", "content": "You are a careful assistant. Answer plainly and completely."},
        {"role": "user", "content": f"Reference passage {which}.\n\n" + read_text(1900, seed + which)
         + "\n\nList, in about 150 words, the main points of this passage."},
    ]


def read_messages(target_tokens: int, seed: int = SEED, scale: float = 1.0) -> list:
    """A long-read case's messages: one user turn of ~target_tokens of filler and a short question."""
    return [
        {"role": "system", "content": "You are a careful assistant. Answer plainly and completely."},
        {"role": "user", "content": "Here is a long operations log.\n\n" + read_text(target_tokens, seed, scale)
         + "\n\nIn two sentences, say what the log covers."},
    ]


def returning_messages(seed: int = SEED) -> list:
    """The returning-turn case: turn 1's messages; turn 2 is built by the runner from turn 1's answer (the
    reply carried back, re-rendered) plus a new question - the shape port-conv-reuse's card test names."""
    return [
        {"role": "system", "content": "You are a careful assistant. Answer plainly and completely."},
        {"role": "user", "content": "Here is a reference passage.\n\n" + read_text(1900, seed)
         + "\n\nExplain in about 120 words what the passage says about parked sessions."},
    ]


RETURNING_FOLLOWUP = ("Thanks - now, from the same passage, list the three moves the passage names "
                      "(pin, stream, evict) in one sentence each.")


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(prog="scratch/card-137/corpus.py", description=__doc__.splitlines()[0])
    ap.add_argument("--make-edit", metavar="FILE", default=None, help="write the six edit entries to FILE and exit")
    ap.add_argument("--read", type=int, metavar="TOKENS", default=None,
                    help="print one read prompt's text aimed at TOKENS (the runner calibrates it)")
    ap.add_argument("--seed", type=int, default=SEED, help="the corpus's seed (default: the house seed)")
    ap.add_argument("--selftest", action="store_true", help="the determinism + shape checks (no server, no GPU)")
    a = ap.parse_args(argv[1:])
    if a.make_edit:
        n = write_corpus(Path(a.make_edit))
        print(f"corpus: wrote {n} entries to {a.make_edit}")
        return 0
    if a.read:
        sys.stdout.write(read_text(a.read, a.seed))
        return 0
    if a.selftest:
        # determinism: two builds of everything agree byte for byte
        assert read_text(30000, a.seed) == read_text(30000, a.seed)
        assert filler_sentences(10, a.seed) == filler_sentences(10, a.seed)
        assert read_text(30000, a.seed) != read_text(30000, a.seed + 1)
        e1, e2 = make_entries(), make_entries()
        assert json.dumps(e1) == json.dumps(e2) and len(e1) == 6
        names = [x[0] for x in e1]
        assert names == ["doc_edit", "yaml_edit", "prose_redline", "template_fill", "edit_file_hunk",
                         "context_edit_32k"], names
        for name, msgs, mx in e1:
            assert isinstance(mx, int) and mx > 0 and msgs and all(
                isinstance(m, dict) and m.get("role") in ("user", "assistant") for m in msgs), name
        for fn in (solo_messages, lambda s=SEED: two_chat_messages(1, s),
                   lambda s=SEED: read_messages(30000, s), returning_messages):
            msgs = fn()
            assert msgs and all(isinstance(m, dict) and isinstance(m.get("content"), str) for m in msgs)
        # the corpus file round-trips
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.jsonl"
            assert write_corpus(p) == 6
            back = load_corpus(p)
            assert [x["name"] for x in back] == names
        print("corpus selftest: OK (determinism, the six entries, the case prompts, the JSONL round-trip)")
        return 0
    ap.error("nothing to do: --make-edit FILE, --read TOKENS or --selftest")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))