# REVIEW-RESULT.md - turnreuse-eos: MERGE-WITH-NITS

Reviewed `git diff 482bf006e05f4410fa4501245d7d1528f2b0156d..HEAD` (the three commits: c5bf7c920d the red test,
4feaaeb43c the fix, 68cdf7df81 the report; serve/qfn_engine.py +34/-15, serve/test_qfn_turn_reuse.py +171/-2,
REPORT-turnreuse-eos.md) read-only against PLAN-turnreuse-eos.md and REPORT-turnreuse-eos.md. Verdict: the fix is
correct, the feature-OFF paths are unchanged, no lock/thread/stdout issue, the test really exercises the change
(red re-proved live against the pre-fix engine, green at HEAD) - and the only findings are three report-accuracy
nits (two stale line citations, one swapped pair of splice-line token counts). No code finding of any severity.

## The finding, independently confirmed

The report's §1 chain holds at HEAD, every link checked:

- `TurnReuse.remember`'s only production callers are now the two ends of a reply (serve/qfn_engine.py:2712 and
  :2746; the grep finds no other `.remember(` in serve/ outside the definition at :2405 and the tests).
- The consumer's stop-token break is real: `quoted` excludes eos_ids (serve/server.py:8310-8312), so an engine
  EOS token (in stop_ids, server.py:4262-4270) ends the answer `finish = "stop"` -> break
  (serve/server.py:8313, 8339-8340); the thinking-state variant ends the same way (serve/server.py:8255-8266).
- The break unwinds to the generator's finally: run()'s `finally: gen.close()` (serve/server.py:8528-8531) ->
  attempts()'s `finally: sliced.close()` (serve/server.py:8151-8152) -> _sliced's `finally: gen.close()`
  (serve/server.py:7701-7702) -> generate()'s `yield from generate_batched` (serve/qfn_engine.py:3086) ->
  GeneratorExit at the decode loop's `yield t` (serve/qfn_engine.py:2696) - before the generator can read the
  BDONE behind the EOS itself.
- The finally's #1869 path (serve/qfn_engine.py:2734-2739) reads that BDONE (`_bdone_after_eos`, :2143-2160) and
  applied the figures - and pre-fix remembered nothing there (the diff's removed lines show exactly
  `self._apply_bdone(bd.split()); bdone_in = True`). So an EOS-ended reply left the ring empty and the splice
  (serve/server.py:6928-6941 -> TurnReuse.splice, serve/qfn_engine.py:982-1035) never fired. Confirmed from the
  code; the production-log count is left to the manager (INFO-1).

## Correctness - no finding

1. The helper is the old block verbatim (serve/qfn_engine.py:2386-2407 vs the diff's removed lines: same cancel
   guard, same `_turn`/`_turn_hist` handling, same `remember(list(prompt), list(out[gen0:]) if gen0 is not None
   else [], ...)` call) - the decode loop's path is byte-identical in behaviour, and the module's 28 pre-existing
   tests pass unchanged at HEAD.
2. The decode-loop call site keeps its position and guards (serve/qfn_engine.py:2712, after the nonfinite/vram/ram
   raises at :2703-2707, which always raise - raise_bad_finish, :384-391 - so remember is unreachable for those
   finishes there).
3. The finally's new guard mirrors that exactly (serve/qfn_engine.py:2745: `len(f) < 4 or f[3] not in
   ("nonfinite", "vram", "ram")`): a truncated BDONE (len < 4) remembers, as the decode loop would (its `f[3:4]`
   checks do not match); a state-dropping finish remembers nothing, as the decode loop's pre-remember raise means.
   The figures still take the BDONE (`_apply_bdone`, :2738 - unchanged behaviour).
4. No double-remember: the decode loop sets `phase = "none"` (:2698) before returning at BDONE, so the finally's
   `phase == "slot"` gate (:2734) is false on a reply the decode loop already remembered.
5. The gen0-None edge (a close between the admission and :2669, e.g. at the pending drain :2631-2634 while
   phase is already "slot"): the helper passes `[]` for gen and remember refuses an empty gen
   (serve/qfn_engine.py:962) - no record. Verified the edge exists and is covered.
6. The record's gen is `out[gen0:]` - the same expression the finally's own slot_held update uses
   (serve/qfn_engine.py:2769) and the decode loop's remember used - so the record and the slot's held stream agree
   by construction; the admission's own token is counted once on both admission shapes (gen0 = len(out) direct,
   :2669, vs len(out) - 1 after the pending drain - the test's rec["gen"] == [65, 66, 67, 68, 248046] pins it).
7. A cancelled reply remembers nothing (helper's first guard, :2393-2394) - unchanged. A reply ended at a stop
   token outside the engine's EOS_IDS is still not remembered (the finally's gate :2734 is pre-existing) - the
   report's open question 3, out of scope, flagged there.

## Feature OFF - unchanged

- An engine without turn_reuse: prepare attaches `_turn` only when the engine has one
  (serve/server.py:6928-6930, `getattr(self.engine, "turn_reuse", None)`), so remember returns at the helper's
  second guard (serve/qfn_engine.py:2395-2397) - the non-QFN path never reaches the new code.
- A request without `_turn`, a cancelled request, a bad-finish BDONE, a non-EOS ending: all return/remains as
  before (above). The only behaviour change in the whole diff is the intended one: a completed, non-cancelled,
  `_turn`-carrying reply that ended at the engine's EOS is now remembered.
- The splice's own rules are untouched (serve/qfn_engine.py:982-1035); a verbatim client is still not counted as
  a hit (:1029-1032, pinned by test_a_verbatim_client_is_not_counted_as_a_hit). The prompt/answer-change analysis
  (REPORT §5) is the feature's designed semantics (the M3 guard comment, serve/qfn_engine.py:1015-1021), not a new
  risk - the manager's judgement is asked for plainly (REPORT §9.2).

## Locks, threads, stdout - no finding

- TurnReuse.lock is a plain threading.Lock (serve/qfn_engine.py:946), acquired only inside remember/ready/splice/
  figures/forget and never nested (the remember body's `with self.lock`, :967, holds nothing else; splice's
  acquisitions at :994/997/1030/1033 are sequential). No nested acquire of a non-reentrant lock anywhere in the
  change.
- Both new call sites run without holding slot_cv or the control lock: the decode-loop one at :2712 (no `with`
  open there), the finally one at :2746 (before the finally's first slot_cv block at :2754). `_apply_bdone`
  (:2130-2141) and `_bdone_after_eos` (:2143-2160) take no locks.
- Threads: the finally's remember runs on the request's thread (the close chain above), while the slot is still
  claimed - the release code (slot_busy/slot_claims, :2771-2774) comes after, so the record and the slot's state
  cannot diverge mid-release. remember itself is O(1) under a lock held only for a deque append.
- Stdout: no new print surface - the helper prints nothing, remember prints nothing; the splice line is the
  pre-existing prepare print (serve/server.py:6937-6938). Line interleaving unchanged.

## The generated-file question - the disclosure is accurate

The brief's rule (change engines/qfn/serve/server.py, re-run tools/saguaro/extract_qfn_engine.py) names files
this tree does not have: 3b064de7d9 (an ancestor of HEAD, verified) deleted engines/qfn/serve and the generator
("The generated file is now edited directly"), and serve/qfn_engine.py:3 says "This file is the source: edit it
directly." The rule is moot for this tree; the coder's disclosure (REPORT §0) is prominent and correct, and the
deleted server was read from git history only (its quote in REPORT §6 - the service-level remember after the token
loop for any end but a disconnect - is consistent with the deletion commit's description).

## The tests - they really exercise the change (red re-proved live)

- GREEN at HEAD, run twice (full module and the EngineRemembers class): `Ran 30 tests ... OK` - the plan's named
  module, CPU only (fake engine subprocesses behind the real StrataEngine), no card.
- RED re-proved against the pre-fix engine: the base commit's serve/qfn_engine.py dropped into a scratch/ copy of
  the tree (scratch/redroot/, the test self-resolving ROOT from its own __file__) - `Ran 30 tests ... FAILED
  (failures=1)`, the one failure test_a_reply_that_ends_at_the_stop_token_is_remembered_too with exactly the
  report's message ("the reply ended at the stop token and was never remembered (PLAN-turnreuse-eos)"), the other
  29 passing - matching REPORT §7.1 claim for claim. The nonfinite test is green pre-fix, as the report discloses
  (it pins the guard the fix adds).
- The EOS test drives the real path end to end: Service.prepare (attaching _turn/_gen_tail) -> openai_chunks/
  openai_collect through the real StrataEngine -> the consumer stops at 248046 (EosTok's eos_ids keep it from
  being "quoted") -> the finally reads the BDONE -> the record is asserted (ids == the prompt as sent, gen ==
  [65, 66, 67, 68, 248046] - the admission's token and the EOS included) -> the next request splices (hits == 1,
  the spliced prompt starts with ids + gen) - and the run prints the very line the production log is counted by.
- The run at HEAD shows the EOS test printing "332 tokens of its spelling set aside for the 5 the engine wrote"
  and the pre-existing slot-answered test "320 tokens ... the 5" - see NIT-1 (the report has the two swapped).

## Findings

NIT-1 (report accuracy - the swapped splice-line counts). REPORT §4 (REPORT-turnreuse-eos.md:126-128) and §7.2
(:260-262) say the new EOS test prints "320 tokens of its spelling set aside for the 5 the engine wrote"; §7.3
(:265-266) says "332-token prompt for the pre-existing test, 320-token for the EOS test". Measured twice at HEAD
(both a full-module run and a class-only run agree): the EOS test prints 332, the pre-existing
test_a_turn_a_slot_answered_is_remembered_and_the_next_one_splices prints 320 - the two are swapped. The counts
are deterministic (template + tokenizer per test); the substance is unaffected (both splice, both gen 5, the EOS
test fires the new finally path - red/green verified above). A manager reconciling the report against their own
run would read the numbers the wrong way round.

NIT-2 (report accuracy - stale line citations in §1.3). REPORT-turnreuse-eos.md:58 cites qfn_engine.py:3067 for
generate()'s `yield from generate_batched` and :2674 for the decode loop's suspended `yield t`; at HEAD those are
serve/qfn_engine.py:3086 and :2696 (the cited numbers are the pre-fix positions - the fix added 19 net lines
above them; every other citation in the report checks out at HEAD, so this is a mixed pre/post-fix citation, not
a wrong claim).

NIT-3 (report accuracy - one citation in §1). REPORT-turnreuse-eos.md:78-79 cites qfn_engine.py:2609-2612 for
"the one edge where the finally runs before gen0 is set (a close during the admission's pending drain)"; the cited
lines are inside the queued-admission branch. The window where phase is already "slot" and gen0 is still None is
the pending drain at serve/qfn_engine.py:2631-2634. The defensive behaviour itself is correct as described
(remember refuses an empty gen, :962 - verified), only the citation is off.

INFO-1 (the plan's production-log count is owed to the manager, as the report states). PLAN's log count
(/opt/llm/saguaro/saguaro-qwen4-35b-a3b-ud-q4_k_xl.log) could not be run here (the run's constraint forbids
out-of-worktree paths) and no copy exists in the tree; the report confirms the finding from the code alone (§1,
verified above) and leaves the grep one-liner (REPORT §2, §9.1). Expected 0 pre-fix on any run - the path cannot
print the line (the code chain above proves it). The count is a post-deploy witness, not a merge gate.

INFO-2 (no test pins the `_turn_hist` boundary on the new finally path). The resumed-call test covers the
decode-loop side (test_a_resumed_call_is_remembered_from_the_original_prompt_s_length); nothing exercises a
resumed call that ends at the engine's EOS through the new call site. The helper is shared verbatim and both call
sites pass the same arguments (prompt, ids, out, gen0, sampling, cancel), so drift is unlikely - noted, not owed.

## Checks run and their results

- `git diff 482bf006e05f4410fa4501245d7d1528f2b0156d..HEAD`: three files only (the two code files + the report);
  `git diff --check` clean; no absolute paths, keys or secrets in the code diff (the /opt/llm mentions are the
  report's manager one-liner and the sanctioned interpreter path, both disclosed, the log itself untouched);
  commit trailers empty (no Co-Authored-By/Assisted-by lines); each commit names one path (test / engine / report).
- The plan's module, one at a time, CPU only: `serve.test_qfn_turn_reuse` - Ran 30, OK (twice at HEAD), plus the
  pre-fix red run (Ran 30, failures=1) from scratch/redroot/. No GPU, no engine, no nvidia-smi; the only
  processes were the venv python and the tests' own fake-engine subprocesses.
- Every code citation in the report spot-checked at HEAD (the helper :2386-2407, both call sites :2712/:2746, the
  guards :2703-2707/:384-391, remember :950-969, the lock :946, splice :982-1035, _apply_bdone :2130,
  _bdone_after_eos :2143, EOS_IDS :707, forget-on-restart :1347-1348; server.py :4262, :6928-6941, :8310-8313,
  :8255-8266, :8528-8531, :8151-8152, :7701-7702, :9885-9886) - all hold, except the three citations in the
  nits above.
- The source-file disclosure verified: 3b064de7d9 is an ancestor of HEAD and deleted engines/qfn/serve +
  tools/saguaro/extract_qfn_engine.py; serve/qfn_engine.py:3 declares itself the source.

## GPU / card checks left to the manager

None owed from this change: pure Python in the engine driver, no compile, no engine code, nothing card-bound; the
module's tests are CPU-only by construction. The report's optional live witnesses (REPORT §10) are listed for the
manager: the production-log count (§2/§9.1, expected 0 pre-fix), and on a fresh server a real two-turn agent chat
whose second turn should log "[saguaro] the reply the client sent back is the engine's own: ..." with the TTFT
drop and the /metrics turn_reuse hit. The Mac note's card checks (generate.cpp compile, the parklast shape) belong
to the turn3-reuse bundle, not this fix (no C++ touched).

## Compliance

REVIEW-RESULT.md is the only file written and committed (force-added past the shared info/exclude that names it at
line 42, the house way); no code edited, nothing else committed; the plan's named module run one at a time (the
red/green runs above); no GPU touched; no sub-agents; no questions asked; relative paths only (the one absolute
path, /opt/llm/saguaro/.venv/bin/python, is the sanctioned interpreter); no cd, no git stash, no pkill/pgrep -f,
no git add -A; scratch artifacts left as evidence (scratch/redroot/ - the pre-fix tree the red run used, with
scratch/redroot/{engines,tools,data} symlinks and the saguaro_version.py link into the worktree root; scratch/
CONFIRM-*.md and the two PR diffs the coder left).