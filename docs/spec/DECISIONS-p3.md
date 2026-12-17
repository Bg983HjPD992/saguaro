# Ken's answers to the P3 breakdown's open questions (p3/P3-BREAKDOWN.md), 12-16

- Q6 recent_s: SIGNED 120 s (Ken 12-16: the 1.3.6 turn-save measurement - 60 s ~90 % of agent gaps, 120 s halved the saves, ~95 %;
  same agent-turn use). No new measurement needed.
- Q7 D-002 order: implement D-002 as signed (idle slots give way before the expert VRAM cache is emptied); the G3
  resume and lone-chat-after-a-neighbour arms decide; any regression goes to Ken.
- Q11 binding on Metal/Windows: keep today's copy-into-slot as a declared third binding `copy` in 1.4.0 (beside remap
  and pointer tables, PERF-7 extended); platforms with no remap path use it.
- Q15 the Mac's 2 x 1M: the manager checks the Mac's live config first (asked 12-16).
- The other open questions: as the breakdown recommends.

## CHANGE (Ken 12-16, supersedes the "refuse at load unless forced" rule: Q1-b round 1, r2-Q2 force flag, CTX-3/CTX-7)
- 1.4 does NOT refuse a config at load for over-allocated context (K/V at full context x conversations beyond what
  RAM/VRAM can really back). It loads, warns, and FLAGS it: "people should be allowed to make their own poor choices,
  though we can flag them as being bad".
- The flag: (1) the context bar's red segment from the right edge (the unbacked part), with the in-use segment drawn
  over it; (2) a red notice at the TOP of the Monitor page saying the config is over-allocated for the RAM really
  available, with the numbers (an explicit exception to "no new text on the page"; only shown when over-allocated);
  (3) the load-time warning line, /metrics and /health.
- Refusal at load stays ONLY where the model physically cannot run (weights + the minimum working set do not fit) -
  the standing "support everyone viable" rule.
- The force flag (CTX-7, r2-Q2) is no longer needed for over-allocation; keep it only if a physical-fit refusal ever
  needs an override, else drop it from P3 (p3-force) - the manager adjusts the P3 briefs.
