# REPORT-mac-coldstart-diverge.md

PLAN-mac-coldstart-diverge (1.3.8, small, host mac) - why the first temp-0 answer after a cold start differs.
Base saguaro/q1-rel-137 (HEAD cde67168cb). Code reading only, as the plan scopes it: no GPU work was done
(no engine built or run, no card touched), no fix was made (see the verdict), and the report is the only
file written and committed - the repro script lives in scratch/ (gitignored by house rule) and is embedded
verbatim below so the committed report is self-contained.

VERDICT (up front): rounding-class, acceptable per our rules - NOT a state bug. The first request after a
cold start runs with a different expert-pool resident set / slot layout, a possibly different decode path
(MTP switches on between request 1 and request 2 once the arena fills), and first-run ggml-metal kernel
state than every later request. ggml-metal picks its matrix kernels by the column count and its expert
kernel's thread mapping by the pool tensor's shape - the engine's own comments and docs say so - so those
differences move the last bits of the routed-expert products (~1e-6, the class docs/METAL.md:188-190
documents for verify windows: "a window's rows are not the same bits as single tokens (within 4.9e-6 ...
ggml-metal picks its matrix kernel by the column count, so where two tokens nearly tie, a window of another
length can pick the other one"). A ~char-119 divergence is exactly a near-tie greedy argmax flipping on
those last bits. The in-memory prefix snapshot's omission of the DSA rows is benign for the reuse path
(argued in section 3, not a bug); no clear state bug of < 30 lines exists to fix.

## 1. The two paths, request 1 vs request 2

Request 1 (cold). snap_pos is -1 after load (glm_metal.cpp:709 calls reset(), which sets it at
glm_metal.cpp:912), so the prefix-reuse gate at serve.cpp:315-318 fails (it needs snap > 0). The engine
takes the cold path: init_slots(), a disk-slot save/restore attempt that finds nothing on a first start,
then model.reset() (serve.cpp:319-332). The prompt [0, target) is read by forward() in slices of `chunk`
(512 tokens by default, serve.cpp:141; SAGUARO_METAL_PP_CHUNK overrides, serve.cpp:579) at serve.cpp:341-353;
target is glm_snapshot_target(prompt) = n-1 (or n-2 for an assistant/think ending,
glm_prefix_snapshot.hpp:9-14). After the read loop, snapshot_save() (serve.cpp:357), cached = prompt[0..target)
(serve.cpp:358), then the generation suffix [target, n) is forwarded (serve.cpp:360) and the first token is
picked from its logits (serve.cpp:478).

Request 2 (same prompt). The gate now passes: snap = target = cached.size() <= target, tokens equal, image
hash equal, and snapshot_restore() succeeds (serve.cpp:313-318), so reuse = target and the read loop at
serve.cpp:341-353 does not run at all - the prompt is NOT recomputed. snapshot_save() runs again (it is a
no-op re-save of the just-restored state), the same suffix forward runs (serve.cpp:360), and generation
proceeds identically in code (serve.cpp:460-522).

So the model state entering generation is, by construction, the same in both requests - IF the snapshot is
complete and IF nothing else differs. Section 3 checks the first; sections 2 and 4 cover the rest.

## 2. What differs between request 1 and request 2 (the plan's list)

(a) Expert-pool resident set and slot layout - the plan's "expert placement". At load, when a ranked
profile exists and the pool is not all-resident, warm() fills the active slots in rank order and stamps
recency by rank (glm_metal_load.cpp:473-491, expert_pool.cpp:386-412). Request 1's MoE layers then cut the
graph after each router (glm_metal.cpp:455-470: the cut happens exactly when !all_resident()), the host
reads the selected experts and calls pool.ensure() (glm_metal.cpp:683-688), which evicts LRU-first and
loads the prompt's working set into whatever slots are free at that moment (expert_pool.cpp:414-469) - a
layout that differs from warm()'s. By request 2 the pool already holds request 1's working set, so ensure()
hits and no slot changes hands. The slot numbers fed to ggml_mul_mat_id therefore differ between the two
requests (slots -> I32 ids input at glm_metal.cpp:532-536, used by mm_id/experts_out at
glm_metal.cpp:106-119 and 506-520). Note what does NOT differ: the engine's own accumulation over the
n_expert_used partial sums is in ids order, i.e. the router's top-k order (glm_metal.cpp:514-516), which is
deterministic per prompt - so the engine side of the summation order is identical in both requests; any
order/tiling change would be inside ggml-metal's kernel for the differing shapes/states, and ggml is not
vendored here (third_party/ggml/ holds only VERSION.txt and patches), so that layer cannot be read in-tree.

(b) MTP switching on between the two requests (when experts stream - the gate Macs' default config).
mtp_wanted defaults to experts_all_resident (serve.cpp:585), which is the pool's state at load
(glm_metal_load.cpp:494). A streamed arena (SAGUARO_METAL_STREAM=1 with SAGUARO_METAL_ARENA_GB - what
saguaro.py:12359-12361 sets for Macs) starts not-all-resident, so request 1 decodes plain: one forward per
token, T=1 (serve.cpp:507-521). After request 1's DONE, grow_pool() extends the arena with memory freed
during the request (serve.cpp:542-544), and once every expert has a slot (holds_all(), expert_pool.hpp:89)
mtp_auto turns MTP on with a fresh DraftLength (serve.cpp:547-551; start_ = SAGUARO_GLM_MTP_START default 2,
spec.cpp:19-29, and choose() returns start_ while rounds_ < 6, spec.cpp:34). Request 2 then drafts and
verifies in windows: T = 1 + drafts rows per verify forward (decode_mtp -> decode_spec -> forward_window,
serve.cpp:500-506, spec.cpp:96-139, glm_metal.cpp:737-759) instead of T=1. This is the plan's "the first
window's kernels": docs/METAL.md:188-190 and the window test's tolerance (docs/METAL.md:215: "tokens =
plain decoding's | equal; logits within 4.9e-6") put the window-vs-single-token difference at ~1e-6 and say
 outright that a near tie can pick the other token. It also explains the gate's other half - "the later lone
run equals the concurrent run byte for byte": from request 2 on, the decode path, the resident set and the
draft length are all in the same steady state, so every later request agrees.

(c) First-run Metal pipeline/kernel state. Request 1 is the first to meet each kernel shape, so ggml-metal
builds pipeline state lazily per shape. Nothing in this tree shows that changing bits (ggml-metal has no
autotune), and it cannot be confirmed off-card; listed for completeness because the plan names it.

(d) CPU fallback placement. Under first-request memory pressure the scheduler can land graph nodes on the
CPU backend instead of the GPU (debug switch SAGUARO_METAL_SPLITS prints exactly which nodes,
glm_metal.cpp:636-645), and CPU vs GPU matmul round differently - the plan's "CPU vs GPU experts round
differently". The pool's own buffers are GPU-mapped host memory when a device is present, else plain CPU
buffers (expert_pool.cpp:338-339), but that choice is made once at init and is the same for both requests.
Like (c), this is settled only on the card (the SPLITS log), not in this tree.

## 3. What was checked and ruled out: the snapshot path is state-consistent

The in-memory snapshot saves and restores only the KDA recurrent state and the host-side bookkeeping:
snapshot_save() copies conv/ssm per layer and records pos, hx_pos, the hidden row (glm_metal.cpp:925-937);
snapshot_restore() copies them back, restores pos/hx_pos/hx_col/hid_host, calls dflash_forget(pos) and
clears win_T (glm_metal.cpp:939-954). It does NOT save the DSA rows lat/ikg/pooled
(glm_metal_impl.hpp:62-64, written by dsa_write at glm_metal.cpp:238-264), while the disk-slot snapshot does
serialize those rows (slot_metal.hpp:32-33). That asymmetry looks like a state bug and is not one:

- Rows [0, target) of lat/ikg/pooled were written by request 1's prompt read and are never overwritten
  before request 2 reads them: request 2 does not re-read the prompt (section 1), and its generation only
  writes rows >= its current position.
- Rows >= target are rewritten by request 2's own dsa_write before any attention reads them - in dsa(),
  dsa_write(il, x, p0, T) at glm_metal.cpp:275 runs before the selection gathers at glm_metal.cpp:304-381 -
  so no read can observe a stale row.
- The null cell (lat row n_ctx, which the masked dsa_mm padding relies on reading as zero,
  glm_metal.cpp:285-288, 297-298) is never written by dsa_write (pst < n_ctx), so it holds its allocation
  value in both requests equally - it cannot produce a request-1-vs-2 difference. (See INFO-1 below.)
- The disk path carries the DSA rows precisely because it restores into a fresh process where rows [0, pos)
  were never written; the in-memory path does not need them for the same-prompt reuse it gates on
  (serve.cpp:315-318 requires the new prompt to start with all of cached).

The remaining state - conv/ssm, pos, hx_pos/hx_col/hid_host, win_T, the DFlash ring - is saved/restored or
recomputed consistently (glm_metal.cpp:925-954 vs 909-923), and the suffix forward plus the first pick are
the same code in both requests (serve.cpp:360, 478). Entering generation, the two requests therefore see
the same model state; the divergence cannot come from the snapshot path.

## 4. Likely cause and classification

For the gate's streamed-expert configuration the primary cause is (b): MTP switches on after request 1 once
grow_pool() fills the arena (serve.cpp:542-551), so request 1 decodes with T=1 forwards and request 2 with
T>1 verify windows; ggml-metal's column-count-dependent kernel choice makes the window rows differ from
single tokens by ~1e-6 (docs/METAL.md:188-190, 215), and the first near-tie - here around char 119 - flips
the greedy argmax. The cold expert-pool layout and slot placement (a), first-run kernel state (c) and any
first-request CPU fallback (d) contribute last-bit differences of the same class; on an all-resident gate
config (MTP on for both requests) (a)/(c)/(d) are the whole story, with the same rounding-class verdict.
The engine already documents and mitigates this class everywhere it matters: float weights are routed to
per-column f32 matvecs so prompt and decode agree bit for bit (glm_metal.cpp:85-105, docs/METAL.md:220-222),
the DSA selection is padded to kMmMinK with masked null cells for exactly the "a cold and a warm prompt,
sliced differently, would gather the same token with different kernels" reason (glm_metal.cpp:285-298), and
the window test's contract is logits within 4.9e-6 (docs/METAL.md:215). The expert pool's slot layout and
the window column count are the remaining axes the engine does not (and, for kernel-internal tiling, cannot)
pin. Classification: rounding-class - acceptable per our rules. No fix: the plan's bar is "a clear state
bug of < 30 lines", and section 3 shows there is none; the only code shape that could be changed is
cosmetic (e.g. zeroing the null cell in reset(), INFO-1), which would not affect this divergence.

## 5. The 2-request repro

scratch/repro_coldstart_2req.py (kept out of git by the scratch/ ignore; embedded here verbatim so this
report is self-contained). It starts the engine cold, sends the same temp-0 request twice, prints the first
differing token and the surrounding ids, surfaces the stderr lines that say whether the pool grew / MTP
turned on, and with --third confirms request 2 == request 3 (the steady state the gate observed). Run it on
the card box with the gate's model and the gate's prompt ids, under the gate's env
(SAGUARO_METAL_STREAM / SAGUARO_METAL_ARENA_GB / SAGUARO_METAL_PP_CHUNK / --expert-profile-save ...):

    python scratch/repro_coldstart_2req.py MAYA_METAL GGUF IDS_FILE [MAX_NEW] [--third] [ENGINE_ARGS...]

What settles which mechanism fired: (i) the stderr "every expert has a slot now: MTP drafting is on" /
"the expert pool grew" lines after request 1 - if present, mechanism (b) is live; (ii) re-run with
SAGUARO_GLM_NO_MTP=1 (or --no-mtp): if the divergence disappears, it was the window-vs-single-token kernel
choice; if it persists, it is (a)/(c)/(d); (iii) re-run with SAGUARO_METAL_SPLITS=1 and diff the two
requests' CPU-node lists to test (d); (iv) SAGUARO_METAL_POOL_DEBUG=1 shows warm()'s load-time layout for
(a). A run with SAGUARO_METAL_PP_CHUNK=1 on request 1 (forcing one-token prompt slices) separates the
prompt-read slicing from the decode-path effects.

```python
"""scratch/repro_coldstart_2req.py - the 2-request repro for PLAN-mac-coldstart-diverge.

Starts maya-metal --serve COLD, sends the same temp-0 request twice, and reports the first
differing token.  A third request (optional) confirms request 2 == request 3 (the steady state).

    python scratch/repro_coldstart_2req.py MAYA_METAL GGUF IDS_FILE [MAX_NEW] [--third] [ENGINE_ARGS...]

IDS_FILE is one comma-separated token-id line (the gate prompt).  ENGINE_ARGS are appended to the
engine command line (e.g. --expert-profile-save PATH, --no-mtp, --max-context 4096).  Set the same
env the gate uses (SAGUARO_METAL_STREAM / SAGUARO_METAL_ARENA_GB / SAGUARO_METAL_PP_CHUNK ...).

Diagnostics that disambiguate the cause (set in the env before running):
    SAGUARO_METAL_SPLITS=1     which graph nodes fell back to the CPU backend (CPU vs GPU rounding)
    SAGUARO_METAL_PROFILE=1    per-graph node count + ms (first-request graph shape)
    SAGUARO_METAL_POOL_DEBUG=1 pool group layout at load (warm() slot plan)
The engine's stderr also prints, after each request, whether MTP turned on once the pool held every
expert ("every expert has a slot now: MTP drafting is on", serve.cpp:550) and the grow_pool line.
"""
import os
import subprocess
import sys


def launch(exe, gguf, extra):
    p = subprocess.Popen([exe, "--serve", "--gguf", gguf, "--max-context", "4096", *extra],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, bufsize=1)
    for line in p.stdout:
        if line.startswith("READY"):
            return p
    raise SystemExit("maya-metal exited before READY")


def gen(p, max_new, ids):
    p.stdin.write(f"GEN {max_new} temperature=0 {','.join(map(str, ids))}\n")
    p.stdin.flush()
    toks = []
    for line in p.stdout:
        if line.startswith("T "):
            toks.append(int(line[2:]))
        elif line.startswith("DONE"):
            return toks, line.split()
        elif line.startswith("ERR"):
            raise SystemExit(line.strip())
    raise SystemExit("maya-metal exited mid-request")


def first_diff(a, b):
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i, x, y
    return (len(a) if len(a) != len(b) else -1), None, None


def main():
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    exe, gguf, ids_file = sys.argv[1], sys.argv[2], sys.argv[3]
    rest = sys.argv[4:]
    third = "--third" in rest
    if third:
        rest.remove("--third")
    max_new = int(rest[0]) if rest and rest[0].isdigit() else 256
    extra = [a for a in rest if not a.isdigit()]
    ids = [int(t) for t in open(ids_file).read().strip().replace(" ", "").split(",") if t]

    e = launch(exe, gguf, extra)
    r1, d1 = gen(e, max_new, ids)          # request 1: cold
    r2, d2 = gen(e, max_new, ids)          # request 2: warm (prefix-snapshot reuse)
    e.stdin.write("QUIT\n")
    e.stdin.flush()
    err1 = e.stderr.read()
    e.wait(timeout=60)

    i, x, y = first_diff(r1, r2)
    print(f"req1 tokens={len(r1)} reuse={d1[8] if len(d1) > 8 else '?'}")
    print(f"req2 tokens={len(r2)} reuse={d2[8] if len(d2) > 8 else '?'}")
    if i < 0:
        print("IDENTICAL: request 1 == request 2 (no cold-start divergence on this prompt/model)")
    else:
        print(f"DIVERGE at token {i}: req1={x} req2={y}")
        print(f"  req1[{max(0,i-3)}:{i+4}] = {r1[max(0,i-3):i+4]}")
        print(f"  req2[{max(0,i-3)}:{i+4}] = {r2[max(0,i-3):i+4]}")
    for ln in err1.splitlines():
        if "MTP drafting is on" in ln or "expert pool grew" in ln or "hits /" in ln:
            print("  stderr:", ln.strip())

    if third:
        e = launch(exe, gguf, extra)
        r3, _ = gen(e, max_new, ids)
        e.stdin.write("QUIT\n")
        e.stdin.flush()
        e.wait(timeout=60)
        j, _, _ = first_diff(r2, r3)
        print(f"req2 vs req3: {'IDENTICAL (steady state)' if j < 0 else f'DIVERGE at token {j}'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

## 6. On-card steps for the manager (none run here - no GPU in this environment)

1. Build maya-metal on the card box (cmake/metal_backend.cmake; the engine binary the gates use).
2. Run the repro above with the gate's GGUF, the gate's prompt ids and the gate's env; capture stdout and
   stderr. Expected if the verdict holds: req1 != req2 with the first difference a few dozen tokens in
   (~char 119 after detokenisation), req2 == req3, and the stderr grow/MTP lines present.
3. Disambiguation runs (section 5): SAGUARO_GLM_NO_MTP=1, SAGUARO_METAL_SPLITS=1, SAGUARO_METAL_PP_CHUNK=1,
   SAGUARO_METAL_POOL_DEBUG=1 - each as a separate cold start (the divergence is a cold-start property, so
   every run must restart the engine).
4. The existing off-card-gate metal tests that touch this machinery, for regression context once a fix
   (if any is later chosen) lands: tools/test_metal_serve.py (its PROMPT fixture is 8 tokens on a 256
   context and did NOT show the divergence - consistent with the near-tie needing a real prompt) and the
   metal_model_window / metal_model_big_window fixtures behind docs/METAL.md:215 (window tokens equal,
   logits within 4.9e-6).

## 7. Files changed, tests run, open questions

Files changed: none (no fix - verdict rounding-class, section 4). Committed: this report only, force-added
past the shared info/exclude that names REPORT-*.md, the house way. The repro script is in scratch/
(gitignored by house rule) and embedded verbatim in section 5.

Tests run: none - the plan scopes this run to code reading, and no GPU exists in this environment; the
on-card steps are section 6.

Open questions:
- Which of (a)/(b)/(c)/(d) is THE flip for the gate's exact prompt: section 5's disambiguation runs answer
  it on the card; the code reading narrows it to that set and rules the snapshot path out.
- Whether the gate Macs ran streamed (SAGUARO_METAL_STREAM=1) or all-resident: streamed makes (b) live and
  is the default saguaro.py sets (saguaro.py:12359-12361); all-resident leaves (a)/(c)/(d). The repro's
  stderr capture distinguishes them without a code change.

INFO observations (not findings, not acted on):
- INFO-1: reset() zeroes lat rows [0, n_ctx) but not the null cell row n_ctx (glm_metal.cpp:921), which the
  comment at glm_metal.cpp:916-917 says must read as zero and the masked dsa_mm padding relies on
  (glm_metal.cpp:285-288, 297-298). It is never written, so it holds its allocation value; on Metal that is
  zero in practice, but nothing in the tree pins it. Equal in both requests, so not this divergence; a
  one-line hardening (zero n_ctx + 1 rows) would make the comment's contract explicit.
- INFO-2: the in-memory snapshot carrying no DSA rows is correct only while the reuse gate demands the new
  prompt start with all of cached (serve.cpp:315-318). A future reuse path that restores a snapshot and
  then re-reads overlapping positions would still be fine (dsa_write precedes the reads), but any future
  consumer that reads DSA rows without writing them first would need the disk path's row serialization
  (slot_metal.hpp:32-33) mirrored into the in-memory snapshot.
- INFO-3: ggml itself is not vendored (third_party/ggml/ holds only VERSION.txt and the three patches), so
  the kernel-internal half of the mechanism - how ggml-metal's mul_mat_id/mul_mm tiling and thread mapping
  vary with shape and state - is cited from the engine's own comments and docs, not read from source. That
  is the irreducible limit of an in-tree reading, and why the verdict rests on the documented ~1e-6 class
  rather than on a kernel-level proof.