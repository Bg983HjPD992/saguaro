BLOCKED: item 9's governance layer (conversation-owned K/V - the claims/Broker/give-way integration and the
refusal-path deletions) is blocked on a manager scope decision plus library pieces this tree does not have;
no coder round can land it.

## What is blocked

The plan's ruling 12-21 directs "the conversation-owned K/V ... in this fix pass". Fix pass 3 landed the
implementable core - the conversation-owned books in the Ledger (kv/conv tags + the ledger VA reserve, design
piece 2; commit 216930774, 32 new checks, all read back through a fresh Ledger) - and left the governance
layer that CONSUMES those books: claims admitted at admission, `Broker::grow` inside the claim, the MEM-7
victim order at `recent_s`, `Broker::settle`/`regrow` surplus give-back, the reader's growth through the
Broker queue, and the deletion of the refusal texts / `el_room`/`el_idle_victim`/`el_release`/
`el_give_back_surplus` / `ds4_elastic.hpp` itself (design pieces 3-5, 10; U2's scope). The fourth review
(8602ab0ea's successor) verified every structural ground at the source - this is not a budget or size
judgment:

1. **The Broker has no driver in this engine.** runtime/mem/include/saguaro/mem/broker.hpp:13-14: "The Broker
   is owned by sched and readers ask through its queue - one thread calls it; there is no internal lock."
   `src/ds4/ds4_main.cpp` references no `Broker` and no `ClaimBook` (grep-verified). Standing the
   single-threaded sched driver up is planner-scale work (DESIGN-p7-ds4.md:111 sizes U2 at L, 8-9 h).
2. **`Broker::settle` does not exist, and the Broker has no queue API** - the library carries
   grow/lend/reclaim/note_quiet/has_queued/external_pressure/regrow only (broker.hpp read whole; `has_queued`
   is loan-based). Piece 5's "surplus give-back becomes `Broker::settle`/`regrow` at quiet points"
   (DESIGN-p7-ds4.md:63) and piece 10's reader-growth-through-the-queue cannot be landed against methods the
   library does not have; adding them is a runtime-library change the design puts in P3.
3. **The engine's give-way sources are not `Evictable`s** - no `Evictable` implementation exists in src/ds4/
   or models/ds4/ (grep-verified); `Broker::grow` gives only through registered `Evictable`s (broker.hpp:77-83,
   227-252). Registering the expert VRAM cache / conversation K/V as Evictables is U3's Residency work
   (DESIGN piece 6).
4. **`ClaimBook::grow`'s `kNeedsRoom` has no responder without the Broker** - runtime/conv/.../claims.hpp:45,
   102, 123 ("the broker's job (MEM-7's table)"); and DESIGN-p7-ds4.md:357 (R1): "the refusal/wait paths
   delete only when claims exist". Wiring ClaimBook into the serve loop without the Broker behind
   `kNeedsRoom` is a half-wired governance layer on the engine's most delicate logic, unverifiable at the desk
   (no card, no engine run) - strictly worse than the intact, working paths standing.
5. **The P2.5 binding verdict is pending and the tree says no coder round can produce it** - "rows bound at
   admission/resume per the P2.5 verdict" (DESIGN piece 2): runtime/mem/.../binding.hpp:79-87 carries the
   verdict table with `unknown` as the shipped default, "P2.5's measured remap verdict ... via the manager's
   CB0 card runs ... no coder round can produce it". A manager card action.
6. **The design itself splits this off as P3** - DESIGN-p7-ds4.md:18 lists "claims + Broker + give-way table
   (P3), conversation-owned K/V + binding (P3 item 6)" as NOT landed, separate from the pool; :93: "unit U2
   cannot start before P3's libraries exist." The libraries partially exist (Broker, ClaimBook, binding table -
   all landed and tested); their integration into the engine's admission path is the remainder.
7. **The row's gates are the manager's card work** per ruling 12-21 (GS/G2/G3/GM, decode-during-a-32K-read,
   the 1M step, the pointer-table A/B) - U2's verification cannot run here whatever is landed.

## What was tried

The coder landed everything in this item that the tree admits: the conversation-owned books (piece 2's
deliverable - what "conversation-owned K/V" names at the Ledger level), tested against a fresh Ledger over
the fake (ds4_elastic_pool_test, 106 checks). The review re-verified each ground above at the source (file:line
seats in REVIEW-RESULT.md's headline) - none is a budget or reach judgment the coder may make by deferring,
and none admits a desk-verifiable partial landing: every remaining piece needs one of the missing library
methods, an Evictable registration that is U3's work, the P2.5 verdict, or a card.

## What would unblock it

A manager scope call, either way through:

- **(a) Accept the landed core as unit 2's conversation-owned K/V deliverable** and schedule the governance
  layer as its own unit, as DESIGN-p7-ds4.md's own P3/U2 split does (the design already lists claims + Broker
  + give-way + binding as P3, not landed). Unit 2 then merges on its routing + VMM-into-mem + --describe +
  overheads + conv-owned books, gates and all; the governance layer ships with (or before) U3's Residency
  Evictables, which piece 3 needs anyway.
- **(b) Direct the coder to land specific governance pieces together with the library work they entail** -
  `Broker::settle` + a queue API in runtime/mem, `Evictable` registrations for the engine's give-way sources,
  the ClaimBook wired into the serve loop - accepting that this is the design's U2 at planner scale (8-9 h),
  touching the engine's admission logic, with its gates card-gated.

Either way the P2.5 binding verdict (the manager's CB0 card runs) remains owed before "rows bound at
admission/resume" can land.

## What is NOT blocked (landed and verified this pass)

Item 5 (the pool's rewiring onto the VMM family, 42ac8dd40), item 8 (the named overheads at load, 9d2eadfbd),
NIT-A (ee88b6ed4), and item 9's core (216930774) are all landed, verified at the source by the review, and
green on every plan-named check re-run first-hand (CUDA sm_75 build rc 0, HIP syntax check rc 0, 27/27
targeted CPU tests, check_non_linux FULL rc 0, env_ban, the five gen_* checks, the raw-alloc lint + its test).
The routing is complete (the census re-verified: only the 3 central allocators raw, by design). The raw-alloc
allowlist entry's departure and the row's gates remain manager-owned per ruling 12-21.