"""serve/generate.py - one request's turn, out of serve/server.py
(PLAN-p11-server-split-e; ref/ARCH-16-server-split.md's serve/generate.py line).

The turn's machinery as functions of the Service: the loop guard's server side (`loop_guard_on`,
`guard_piece`, `block_suffixes`, `keep_suffix`, `kept_going`, `tool_blocked`, `tool_repeat`, `loop_noted`),
the fair slices (`sliced`: engine.generate() in fair slices, with its resumed calls - `_resumed_sampling`),
the tool-call log lines (`say_malformed`, `say_repaired`), `run` (the events wrapper) and
`lowered_think_budget` (the output limit's lowering of the thinking budget).  serve/server.py's Service
methods are the thin delegators - move-only, no behaviour changed: the moved bodies call each other
through the Service, so the tests' patches and the later parts' delegators keep holding.

`_answer` stays serve/server.py's: int-p3d edits it (its SCHED-11 wait deadline and its engine-ensure
wait live inside it - the plan's "one an active branch edits stays put").

CPU only; no GPU, no engine, no card.
"""
from __future__ import annotations

import json
import os
import time
from typing import Iterator

from serve import loop_guard
from serve.frontend import CALL_END


def say_malformed(parser):
    """A tool call the parser could not read (it went out as text, or as an incomplete call: OutputParser): the
    whole body in the server window (#613)."""
    while parser.malformed:
        body = parser.malformed.pop(0)
        print(f"[saguaro] a malformed tool call, sent on as written instead of failing the answer "
              f"({len(body)} characters): {body!r}", flush=True)


def say_repaired(svc, parser):
    """#6315 (Strata #4427's line): what the argument repair read of the answer's calls that parsed - the shapes
    named, once per answer; the counter rides /metrics' totals."""
    if getattr(parser, "notes", None):
        with svc.status_lock:
            svc.totals["tool_args_repaired"] = svc.totals.get("tool_args_repaired", 0) + len(parser.notes)
        print(f"[saguaro] {len(parser.notes)} tool call argument(s) repaired: "
              f"{'; '.join(sorted(set(parser.notes)))}", flush=True)


def resumed_sampling(sampling, produced, hist=None):
    """The sampling for an engine call that goes on after `produced`: the thinking budget counts from where it got
    to (and is gone once the thinking was closed), and - when given - `hist`, the length of the ORIGINAL prompt
    (PLAN-port-conv-reuse): the engine remembers the turn by this call's prompt, which is the original plus what
    the earlier segments wrote - its generation prompt is no longer at its end - so the record's boundary must be
    measured from the original length (`_turn_hist`), not from the extended one."""
    tb = (sampling or {}).get("_think_budget")
    smp = dict(sampling or {})
    if isinstance(tb, int) and tb > 0:
        if (sampling or {}).get("_think_end") in produced:
            smp.pop("_think_budget", None)
            smp.pop("_think_end", None)
            smp.pop("_think_soft", None)
            smp.pop("_think_stops", None)
        else:
            smp["_think_budget"] = max(1, tb - len(produced))
            if isinstance(smp.get("_think_soft"), int):
                smp["_think_soft"] = max(1, smp["_think_soft"] - len(produced))
    if hist is not None:
        smp["_turn_hist"] = hist
    return smp


def loop_guard_on(svc, sampling) -> bool:
    """The loop guard for this request: its own "loop_guard" when it sends one, else the server's."""
    own = (sampling or {}).get("loop_guard")
    return own if isinstance(own, bool) else bool(svc.loop_guard)


def guard_piece(svc):
    """The text of a token for the loop guard's tool-call markers: incremental (a character split across tokens
    whole), and a tokenizer without bytes decodes the token alone (no decode of the whole answer a token)."""
    from serve.server import Detokenizer   # (it stays serve/server.py's; lazy: it imports this module)
    d = Detokenizer(svc.tok)
    return d.push if d.inc is not None else (lambda t: svc.tok.decode([t]))


def block_suffixes(svc, blocked, tools, kwargs):
    """{(name, args): (ToolRepeat, ids, thinks)}: for each blocked call (loop_guard.tool_blocked) the prompt that
    follows the model's completed tool-call block when the server answers it itself - its turn close, the tool
    result loop_guard.block_result, a user message loop_guard.block_note and the next assistant turn's opening
    (`thinks`: that opening is an open thinking block, which run() starts with loop_guard.block_steer).  None for
    a template with no supported call boundary or one that does not render a turn as a prefix of the next."""
    call_end = CALL_END
    if getattr(svc.template, "deepseek", False):
        from serve.ds41_encoding import dsml_token, tool_calls_block_name
        # The parser rewrites DSML into CALL_END internally; the prompt and generated token IDs still use
        # the original DSML. Slice after the outer block, not an invoke or a legacy tag inside an argument.
        call_end = f"</{dsml_token}{tool_calls_block_name}>"
    elif getattr(svc.template, "hy4", False):   # (Hy4-flash: the end of its wrapper, after the last call's own)
        call_end = "</tool_calls%s>" % svc.template.hy4_tag
    out = {}
    for key, rep in blocked.items():
        call = {"id": "call_loop_guard", "type": "function",
                "function": {"name": key[0], "arguments": json.loads(key[1])}}
        head = [{"role": "user", "content": "."}, {"role": "assistant", "content": "", "tool_calls": [call]}]
        tail = [{"role": "tool", "tool_call_id": "call_loop_guard", "content": loop_guard.block_result(rep)},
                {"role": "user", "content": loop_guard.block_note(rep)}]
        try:
            p = svc.template.render(head, tools=tools, **{**kwargs, "add_generation_prompt": False})
            f = svc.template.render(head + tail, tools=tools, **kwargs)
        except Exception as e:                  # (a template that wants more than this: notes only)
            print(f"[saguaro] loop guard: cannot block `{rep.name}` with this template ({e})", flush=True)
            return None
        if kwargs.get("enable_thinking") is False and f.endswith("<think>"):
            f += "</think>"                     # (as render_ids)
        if not f.startswith(p) or call_end not in p:
            return None
        out[key] = (rep, svc.tok.encode(p[p.rindex(call_end) + len(call_end):] + f[len(p):], parse_special=True),
                    svc._opens_thinking(f))
    return out


def keep_suffix(svc, tools, kwargs, note=loop_guard.KEEP_NOTE):
    """(ids, thinks): the prompt that follows the model's own last words when it would end its turn short in a
    conversation that repeats itself (loop_guard.stops_short) - the template's turn end, a user message
    `note` (default loop_guard.KEEP_NOTE) and the next assistant turn's opening (`thinks`: an open thinking
    block).  None for a template that does not render a turn as a prefix of the next."""
    mark = "\u2063keep\u2063"                  # (the model's words, wherever the template puts them)
    head = [{"role": "user", "content": "."}, {"role": "assistant", "content": mark}]
    try:
        p = svc.template.render(head, tools=tools, **{**kwargs, "add_generation_prompt": False})
        f = svc.template.render(head + [{"role": "user", "content": note}], tools=tools, **kwargs)
    except Exception:
        return None
    if kwargs.get("enable_thinking") is False and f.endswith("<think>"):
        f += "</think>"
    if mark not in p or mark not in f:          # (the template keeps the assistant's words in the next turn)
        return None
    # what follows the model's own last words: the template's turn end, the note, the next assistant opening.
    # (Not "p's tail plus f past p": a template may render the assistant turn it ends differently from the one
    # before a user message - DeepSeek with no tools opens the current thinking with <think> and the earlier one
    # without, so p is not a prefix of f there; f's own copy of the words is the same position in both.)
    tail = f[f.rindex(mark) + len(mark):]
    if not tail:
        return None
    return (svc.tok.encode(tail, parse_special=True), svc._opens_thinking(f))


def kept_going(svc, kept, text):
    print(f"[saguaro] loop guard: the model would end its turn with nothing ({' '.join(text.split())[:80]!r}): "
          f"kept going ({kept}. time in this answer)", flush=True)
    with svc.status_lock:
        svc.loop_guard_counts["kept_going"] += 1


def tool_blocked(svc, rep, tries):
    print(f"[saguaro] loop guard: `{rep.name}` again after {loop_guard.TOOL_NUDGES} notes ({rep.times} runs, the same "
          f"result): blocked ({tries}. time in this answer), not run - a note, the thinking steered away and on",
          flush=True)
    with svc.status_lock:
        svc.loop_guard_counts["tool_blocked"] += 1


def tool_repeat(svc, messages):
    """The loop guard across turns (loop_guard.tool_repeat): the request's last tool call, made again and again
    with the same arguments and the same result - a user message with loop_guard.tool_note() follows its result
    (inside the result GLM-5.3 ran the call again; as a message of its own it moved on).  Only this prompt changes:
    the client's conversation stays as it sent it (its next request matches the kept one up to that result, so
    only the tail is read again)."""
    rep = loop_guard.tool_repeat(messages)
    if rep is None:
        return messages
    print(f"[saguaro] loop guard: `{rep.name}` {rep.times} times with the same arguments and result: a note after it",
          flush=True)
    with svc.status_lock:
        svc.loop_guard_counts["tool_repeats"] += 1
    return messages + [{"role": "user", "content": loop_guard.tool_note(rep)}]


def loop_noted(svc, act, written: int):
    """A loop the guard broke: a line in the server window, and the Monitor's count."""
    print(f"[saguaro] loop guard: {act.describe()}"
          f"{' (now ' + format(written, ',') + ' tokens)' if act.kind != loop_guard.STOP else ''}", flush=True)
    with svc.status_lock:
        c = svc.loop_guard_counts
        c["detected"] += 1
        c[{loop_guard.PENALTY: "penalised", loop_guard.CLOSE_THINKING: "thinking_closed",
           loop_guard.STOP: "stopped"}[act.kind]] += 1


def sliced(svc, ids, max_new, sampling, cancel, emb, hold, stat, guard=None) -> Iterator[int | None]:
    """engine.generate(), in fair slices (SAGUARO_FAIR_SLICE_S): once this answer has been decoding that long and
    another request waits for the engine, the engine stops here, the FIFO goes to the next request and this one
    queues behind it.  Back in turn, it goes on with prompt + what it already wrote as the new prompt: the
    engine's conversation slots hold this prompt's state, so only the tokens written since are read again (a
    prompt read is ~30x a decode step's speed).  Concurrent chats then all move on instead of waiting behind the
    longest answer, and a short side request (an agent's title, a summary) no longer waits for a whole turn.
    The caller sees one stream of token ids (None: a heartbeat, also while queued again).  `hold[0]` says
    whether this request holds the FIFO now.  Not for image prompts: their state is never kept in a slot.

    R122: a request gives its place up the same way and at once, on the next decode token's tick, where
    `FairLock.step_aside` says so - a LOW one whenever any normal or high request runs or waits (even when a
    place is free: low is "only while idle"), a NORMAL one only for a waiting high one that does not fit -
    and on a read tick (PP/BRP lines) only where the engine keeps a stopped read (PAUSE where it can, QFN's
    cut where its conversation stays live at the token reached; every other engine's read runs to its end).  The same resumed call: prompt + written tokens, _resumed_sampling, the segments'
    stats summed, the same streamed text - and it waits with keep-alives, leaving the line if the client goes.

    With the loop guard (`guard`, serve/loop_guard.py) every id goes through it and the caller gets only what
    lies before the short tail it holds back (what could still be a loop's repeats, at most HOLD_MAX tokens).  A
    loop restarts the engine the same way, at once and still holding the FIFO: prompt + what is kept (the repeats
    not sent yet dropped; after a third loop in the thinking, the model's end-of-thinking token too) with a short repetition penalty, which a call
    of its own ends and the request's own sampling follows; or the answer ends there (LOOP_STOP).  Until then the
    engine calls and their sampling are the ones without it."""
    from serve.server import (LOOP_STOP, PRIORITY_HIGH, PRIORITY_NAMES, fair_read_seconds,
                              fair_read_yield_seconds, fair_slice_seconds, own_prompt_figures,
                              think_boundary)   # (it stays serve/server.py's; lazy: it imports this module)
    produced, cur, left, smp = [], list(ids), max_new, sampling
    segments = []                                   # each slice's DONE (engine.last), summed at the end
    # (R122 + task f1: the level this answer gives its place up at is NOT captured once - a conversation's
    #  own priority can be set from the Monitor while the answer runs, so prio re-reads stat.prio at the top
    #  of every tick: each decision below, and the pause lines under it, run at the level it holds NOW)
    preempt = None                                  # (R122: the higher-priority request this answer gave its
    #  place up for - while it waits, what it waits for; its name goes in the pause lines)
    pos = None                                      # (a read cut: where its PP/BRP tick found it)
    resume_note = None                              # (P124b: a read cut that got its place back: the prompt
    #  tokens it is waiting to log the engine's real reused figure for; None: nothing to report)
    sent = 0                                        # produced[:sent] went to the caller (the guard holds the rest)
    # the thinking budget closed at a sentence's or line's end (THINK_GRACE, #613): past `soft` tokens of
    # reasoning, the first token that ends one is followed by the end of the thinking - this call stops there and
    # the next goes on with it (the engine's own close, its think_budget, comes later, for reasoning with none)
    soft, think_end = (sampling or {}).get("_think_soft"), (sampling or {}).get("_think_end")
    hard = (sampling or {}).get("_think_hard")      # (no engine close: here at the latest - Inkling 2)
    close = list((sampling or {}).get("_think_close") or [think_end])   # (what closes it: Inkling 2's three marks)
    leaves = set((sampling or {}).get("_think_marks") or ())   # (other tokens that end the reasoning)
    soft_text = svc._guard_piece() if isinstance(soft, int) and isinstance(think_end, int) else None
    tail_text = ""
    read_s = fair_read_seconds() if getattr(svc.engine, "multi", 0) else 0.0
    while True:
        last0 = getattr(svc.engine, "last", None)
        smp_call, n_call = guard.sampling(smp, len(produced), left) if guard is not None else (smp, left)
        gen = svc.engine.generate(cur, n_call, smp_call, cancel, embeddings=emb) if emb else \
            svc.engine.generate(cur, n_call, smp_call, cancel)
        slice_s, t0, cut, pausing, claimed = fair_slice_seconds(), None, False, False, False
        preempt, pos = None, None                   # (R122: the pause and its read position belong to THIS
        #  engine call: left over from an earlier one, a plain fair slice would be logged as a priority pause)
        act, got, closed = None, 0, False           # the loop guard's action; this call's tokens; a soft close
        t_read, paused_for = None, set()            # fair reads: the first chunk report's time, who it paused for
        try:
            for t in gen:
                prio = stat.prio                    # (task f1: the conversation's level NOW - a set from the
                if prio != stat.fifo_prio:          #  Monitor lands on the next tick, and the running grant
                    svc.fifo.regrade_held(prio)    #  moves to it at once: the step-aside decision below, the
                    stat.fifo_prio = prio           #  idle rule's count and the pause line's naming all see
                                                    #  the level the answer really runs at from here)
                if resume_note is not None:         # P124b: the resumed read logs the engine's OWN reused
                    kept = getattr(svc.engine, "reused", None)   #  figure (QFN's RESUME line, the same one its
                    if isinstance(kept, bool):                    #  DONE carries). P125l: saguaro-ik2 says no
                        kept = None                               #  RESUME, but its PP line carries a reuse
                    if kept is None:                              #  field (progress_reuse) - and its 0 means
                        kept = getattr(svc.engine, "progress_reuse", None)   #  the read was LOST, said as one
                    if isinstance(kept, int) and 0 <= kept <= resume_note:
                        print(f"[saguaro] priority: the {PRIORITY_NAMES[prio]} prompt read continued: "
                              f"{kept:,} of {resume_note:,} tokens reused", flush=True)
                        resume_note = None
                    elif t is not None or getattr(svc.engine, "progress", None) is not None:
                        #  the old numberless wording for an engine that reports no figure over the pipe
                        #  (GLM's PAUSE keeps by protocol, its line says no number). P125l: it waits for the
                        #  read to report SOMETHING (its first PP line, or a token): the quiet-10 s heartbeat
                        #  that can precede that first line says nothing about whether the engine kept the
                        #  read - the card run logged "continues from where the engine kept it" while its
                        #  first PP reported reuse 0 - and "continues" is only ever claimed once the read
                        #  has actually started reporting
                        print(f"[saguaro] priority: the {PRIORITY_NAMES[prio]} prompt read continues "
                              f"from where the engine kept it", flush=True)
                        resume_note = None
                if guard is None:
                    yield t
                elif t is None:
                    yield None
                if t is None:
                    # SAGUARO_FAIR_READ_S: this prompt read that long (from its first chunk report: a request
                    # queued behind another's read never pauses its own), someone waiting behind it - PAUSE: the
                    # engine stops at a chunk boundary and keeps what it read; the rest after they started
                    pp = getattr(getattr(svc.engine, "_tls", None), "pp", None)
                    if pp and t_read is None:
                        t_read = time.monotonic()
                    if read_s > 0 and t0 is None and not pausing and not emb and not svc.stopping and pp \
                            and pp[0] < pp[1] and time.monotonic() - t_read >= read_s \
                            and getattr(svc.engine, "can_pause", False):
                        paused_for = svc.engine.waiting_behind(2.0)
                        if paused_for:
                            svc.engine.pause()
                            pausing = True
                            print(f"[saguaro] fair read: {pp[0]:,} of {pp[1]:,} prompt tokens read, paused for "
                                  f"{len(paused_for)} waiting request(s); the rest after they started", flush=True)
                    # R122: a read tick and step_aside saying so (a low read beside a running or waiting
                    # person, a normal one for a waiting high that does not fit) - give the place up at once,
                    # no timer, and only for engines that keep a stopped read: GLM by its PAUSE, a multi
                    # conversation engine or solo with keeps_stopped_read (the line engine keeps a cancelled
                    # read, generate.cpp #573; maya-metal drops one, so it never claims it), and QFN by its
                    # cut SOLO (the conversation stays live at the token reached, keeps_stopped_read) - and
                    # since P125m by its cut under --batch too, each leg keeping what it read by ONE mechanism:
                    # an old-school batch admission reads on the engine's own reader thread, which pauses
                    # between two LAYERS of its chunk and is kept with the conversation, rows included
                    # (generate.cpp captures the pause on that leg; the engine's INFO batch line says
                    # layer_pause=1 while SAGUARO_LAYER_PAUSE is on - its pauses_batch_read), so the cut lands
                    # within one layer pass; a slot-admit machine's read (SAGUARO_SLOT_ADMIT) is stopped in its
                    # SLOT and keeps its part there - BRA 0 cancel kept=<n>, the driver books the slot, the next
                    # BGEN continues (the engine says slot_keepread=1 - G10 - and the driver answers it with
                    # keeps_stopped_batch_read). A batch engine saying neither word still drops a cut read
                    # (nothing of it reaches the next BGEN), so its read runs on, as before; every other
                    # engine's read runs to its end rather than lose what it read.
                    if (prio < PRIORITY_HIGH and t0 is None and not pausing and not emb and not svc.stopping
                            and ((getattr(svc.engine, "can_pause", False) and getattr(svc.engine, "multi", 0))
                                 or (getattr(svc.engine, "keeps_stopped_read", False)
                                     and (not getattr(svc.engine, "batch", 0)
                                          or getattr(svc.engine, "pauses_batch_read", False)
                                          or getattr(svc.engine, "keeps_stopped_batch_read", False))))):
                        pos = svc._read_position()
                        if pos and pos[0] < pos[1] and svc.fifo.step_aside(prio):
                            # (the decision held; the last waiter can still have left the line by now -
                            #  name the highest level that runs or waits, or this request's own one)
                            claimed, preempt = True, PRIORITY_NAMES[svc.fifo.highest_active() or prio]
                            if getattr(svc.engine, "can_pause", False):
                                svc.engine.pause()   # (GLM, multi or solo: the state with what it read stays)
                                pausing = True
                            else:
                                cut = True            # (STOP: gen.close() drains to the DONE, the engine keeps
                                break                 #  the conversation at the token it reached)
                    continue
                produced.append(t)
                if soft_text is not None:
                    if t == think_end or t in leaves:
                        soft_text = None            # (closed: by the model, or the engine's budget)
                    else:
                        tail_text = (tail_text + (soft_text(t) or ""))[-16:]
                        if len(produced) >= soft and (think_boundary(tail_text) or
                                                      isinstance(hard, int) and len(produced) >= hard) \
                                and len(produced) < max_new - len(close):
                            closed = True
                if guard is not None:
                    got += 1
                    act = guard.push(t, len(produced)) if not closed else None
                    if act is not None:
                        break                       # (gen.close(): STOP + drain, still holding the FIFO)
                    while sent < len(produced) - (guard.hold if not closed else 0):
                        sent += 1
                        yield produced[sent - 1]
                if closed:
                    break                           # (gen.close(): STOP + drain, still holding the FIFO)
                if t0 is None:
                    t0 = time.monotonic()
                # R122: give the place up at once on this token's tick (as a fair slice does: PAUSE where the
                # engine keeps the state, else cut), not on the SAGUARO_FAIR_SLICE_S timer, where step_aside
                # says so: a low answer steps aside whenever a normal or high one runs or waits - a free place
                # is no shield, low is "only while idle" - and a normal one only for a waiting high one that
                # does not fit (claim_yield's counting: only as many runners as the waiter needs).  Never for
                # a waiter of an equal or lower priority, and never a high answer.
                if (prio < PRIORITY_HIGH and not pausing and not emb and not svc.stopping
                        and len(produced) < max_new and svc.fifo.step_aside(prio)):
                    # (the decision held; the last waiter can still have left the line by now - name the
                    #  highest level that runs or waits (the normal this low one steps aside for is RUNNING,
                    #  not waiting), or this request's own level rather than crash)
                    claimed, preempt = True, PRIORITY_NAMES[svc.fifo.highest_active() or prio]
                    if getattr(svc.engine, "can_pause", False):
                        svc.engine.pause(keep=len(cur) == len(ids))   # its first slice (as a fair slice's)
                        pausing = True
                    else:
                        cut = True
                        break
                if slice_s > 0 and not pausing and not emb and not svc.stopping and len(produced) < max_new \
                        and svc.fifo.waiting() and time.monotonic() - t0 >= slice_s \
                        and svc.fifo.claim_yield(slice_s):     # (one runner a waiter, not every runner)
                    claimed = True
                    if getattr(svc.engine, "can_pause", False):
                        # PAUSE: the engine keeps the state with what it wrote; the tokens it still writes
                        # before its DONE go to the client as usual, so the next prompt continues that state
                        svc.engine.pause(keep=len(cur) == len(ids))   # its first slice
                        pausing = True
                    else:
                        cut = True
                        break
            if pausing:
                done = getattr(svc.engine, "last", None)
                cut = len(produced) < max_new and (done is last0 or (done or {}).get("finish") == "cancel")
        finally:
            gen.close()                             # STOP + drain to this slice's DONE, still holding the FIFO
            if claimed and not (cut and not closed and act is None):
                svc.fifo.unclaim_yield()           # (it ends, or goes on some other way: no place given up)
            fresh = getattr(svc.engine, "last", None)
            if fresh is not None and fresh is not last0:
                segments.append(fresh)
        if closed:                                  # the budget, at a sentence's or line's end: the thinking ends
            later = len(produced) - soft
            canon = svc._closed_as_rendered(ids, produced, think_end) if close == [think_end] else None
            if canon is not None:                   # (as the next turn's history renders it: that turn reuses)
                produced[:] = canon
            else:
                produced.extend(close)
            sent = len(produced)
            soft_text = None
            yield from close
            if guard is not None:
                guard.thinking_closed(produced)
            print(f"[saguaro] thinking reached its budget ({soft} tokens): closed "
                  f"{'at the end of a sentence or line, ' if think_boundary(tail_text) else ''}"
                  f"{later} tokens later; answering", flush=True)
            if cancel.is_set() or svc.stopping:
                break
            cur, left = list(ids) + produced, max_new - len(produced)
            smp = svc._resumed_sampling(sampling, produced, len(ids))
            continue
        if act is not None:                         # a loop: what is kept, then on from there - or the end
            del produced[max(sent, len(produced) - act.drop):]   # (what was sent stays sent: only the held tail goes)
            if act.kind == loop_guard.CLOSE_THINKING:
                produced.append(guard.think_end)
            guard.resume(produced, act)
            svc._loop_noted(act, len(produced))
            if act.kind == loop_guard.STOP or len(produced) >= max_new or cancel.is_set() or svc.stopping:
                break
            cur, left = list(ids) + produced, max_new - len(produced)
            smp = svc._resumed_sampling(sampling, produced, len(ids))
            continue
        if not cut:
            if guard is not None and n_call < left and got >= n_call and produced[-1] not in svc.stop_ids \
                    and not cancel.is_set() and not svc.stopping:
                # the guard's penalty ended that call: on with the request's own sampling, still holding the FIFO
                cur, left = list(ids) + produced, max_new - len(produced)
                smp = svc._resumed_sampling(sampling, produced, len(ids))
                continue
            break
        with svc.status_lock:
            mine = dict(svc.status)
            stat.clear()                            # queued again: not decoding, so no part of the live rate
            svc.active -= 1
            hold[1] = False
            stat.at_engine = False                  # (it holds no engine place: neither read nor write counts now)
            svc.status["busy"] = svc.active > 0
            svc.status["queued"] += 1
            svc._wall_tick()
        waiting = svc.fifo.waiting()
        prio = stat.prio                            # (task f1: take a level the conversation was given while
        if prio != stat.fifo_prio:                  #  this answer ran - its pause point is where the queue
            svc.fifo.regrade_held(prio)            #  claim moves too: the held grant goes over first (the
            stat.fifo_prio = prio                   #  release below names the new level), then the new place
        place = svc.fifo.yield_place(units=1, priority=prio, tag=stat)   # (W3: tagged, so a level set
        #  while it stands in line again moves that place) in line, and the place free, in one step:
        #                                     behind whoever waits now - at its level NOW, so the resumed
        #                                     answer keeps its claim against the queue behind it
        stat.had_to_wait = True                     # (R122, Ken's trigger decision: back in line - a pause or
        #                                     a slice's wait counts as queued once: its client may get the
        #                                     padding / empty events from here)
        hold[0] = False
        if preempt:
            stat.paused_for_priority = True
            if produced:
                where = f"answer paused at {len(produced)} tokens"
            else:
                where = f"prompt read paused at {pos[0]:,} of {pos[1]:,} prompt tokens"
                # P125j: a QFN solo read cut BETWEEN two layers of a chunk says where on its DONE
                # (paused_layer/paused_chunk/paused_at) - name it: the chunk's lower layers were read,
                # and the next call of this prompt goes on at that layer, not at the chunk's end.
                lp = fresh if fresh is not last0 and isinstance(fresh, dict) else None
                if lp is not None and isinstance(lp.get("paused_layer"), int):
                    where += (f", inside chunk {lp.get('paused_chunk', -1)} at layer {lp['paused_layer']}"
                              f" (the chunk from token {lp.get('paused_at', -1):,})")
            print(f"[saguaro] priority: a {PRIORITY_NAMES[prio]} "
                  f"{where} for a {preempt}-priority request ({waiting} waiting)", flush=True)
        else:
            print(f"[saguaro] fair slice: {len(produced)} tokens written, the engine goes to the next request "
                  f"({waiting} waiting); this one continues after it", flush=True)
        try:
            paused_at, noted = time.monotonic(), False
            while not svc.fifo.wait_turn(place, timeout=0.1):
                if cancel.is_set() or svc.stopping:
                    return
                if preempt and not noted:
                    waited = time.monotonic() - paused_at
                    if waited >= 600:
                        # R122: a long pause says so once - the request is never ended or promoted for waiting,
                        # it ends only when its client goes away, asks to stop, or the server stops
                        noted = True
                        print(f"[saguaro] priority: a {PRIORITY_NAMES[prio]} "
                              f"{'answer' if produced else 'prompt read'} has been paused for "
                              f"{int(waited // 60)} min", flush=True)
                yield None                          # keeps the client's watchdog calm while queued again
            hold[0] = True
        finally:
            if not hold[0]:                         # the client went away while queued again
                svc.fifo.leave(place)
            with svc.status_lock:
                svc.status["queued"] -= 1
        if preempt:                                 # R122: its turn again - the answer goes on from exactly the
            stat.paused_for_priority = False        #  token it reached, nothing the engine holds re-read.
            if produced:
                print(f"[saguaro] priority: the {PRIORITY_NAMES[prio]} answer continues", flush=True)
            else:
                # P124b: a resumed READ used to say "continues from where the engine kept it" whether the engine
                # had kept it or not - mortar's switch to another conversation had quietly dropped the partial
                # read, and the "continued" read started from 0 again. The number the engine really reuses only
                # exists on the resumed call (its RESUME line); the line waits for that call's first output.
                resume_note = pos[1] if pos else None
        with svc.status_lock:
            svc.active += 1
            svc.touch_telemetry()
            hold[1] = True
            stat.at_engine = True
            svc.status.update({k: mine[k] for k in ("busy", "phase", "prompt_tokens", "started", "tool", "tail",
                                                     "max_tokens") if k in mine},
                               generated=len(produced))
            svc._wall_tick()
        if paused_for:   # a paused read: back once the requests it paused for have started (else the engine
            until = time.monotonic() + fair_read_yield_seconds()   # takes it up at once, ahead of them)
            while time.monotonic() < until and not svc.stopping and not cancel.is_set() \
                    and not svc.engine.started(paused_for):
                yield None
                time.sleep(0.25)
        if svc.stopping or cancel.is_set():
            break
        if hasattr(svc.engine, "alive") and not svc.engine.alive():   # it died in the request in between
            print("[saguaro] the engine had stopped; starting it again (a minute or two) ...", flush=True)
            svc.engine.restart()
        cur, left = list(ids) + produced, max_new - len(produced)
        smp = svc._resumed_sampling(sampling, produced, len(ids))   # (the thinking budget counts from where it got to;
                                                                      #  the reply's boundary is the original prompt's end)
    if len(segments) > 1:                           # the request's figures, over all its slices
        first, last = segments[0], segments[-1]
        merged = dict(last, prompt_tokens=first.get("prompt_tokens"), reused=first.get("reused"))
        for k in ("generated", "prompt_ms", "decode_ms", "drafts_accepted", "drafts_offered", "hits", "lookups"):
            if all(k in sg for sg in segments):
                merged[k] = sum(sg[k] for sg in segments)
        svc.engine.last = merged
    lastd = getattr(svc.engine, "last", None)
    if isinstance(lastd, dict) and (lastd.get("prompt_tokens") or 0) > len(ids):
        svc.engine.last = own_prompt_figures(lastd, len(ids))   # (the first call's DONE was not seen)
    if guard is not None and not cancel.is_set():   # the end: what the guard still held back
        while sent < len(produced):
            sent += 1
            yield produced[sent - 1]
        if guard.events and guard.events[-1].kind == loop_guard.STOP:
            yield LOOP_STOP                         # (run(): the answer ends here, finish "stop")


def run(svc, ids, thinking, tools, max_new, sampling, cancel) -> Iterator[tuple[str, object]]:
    """Yields ("event", Event) as text arrives, then ("done", {"finish": .., "completion_tokens": ..}).  Inkling 2's
    hidden thinking (prepare: a picture with thinking off, IK2_HIDDEN_THINK) has its reasoning events left out."""
    from serve.server import (IK2_HIDDEN_THINK, reclose_as_reasoning, without_reasoning)   # (it stays serve/server.py's; lazy: it imports this module)
    answer = svc._answer(ids, thinking, tools, max_new, sampling, cancel)
    if getattr(svc.template, "deepseek", False) and svc.think_end_id is not None:
        answer = reclose_as_reasoning(answer)      # (its THINK_CLOSED items: #1392)
    if getattr(svc.template, "inkling", False) and (sampling or {}).get("_prefill") == IK2_HIDDEN_THINK:
        return without_reasoning(answer)
    return answer


def lowered_think_budget(budget: int, max_new, forced: int = 1, *,
                         reserve_answer: bool = False) -> tuple[int, int | None]:
    """-> (budget, soft) for a request whose output limit is `max_new` (None or 0: none): `forced` tokens of the
    close count toward that limit (</think>: 1).  A limit of THINK_TINY_LIMIT or less lowers the budget (a side
    request such as a title must still get an answer: a reserve is kept for it) and leaves it at that - no soft;
    a larger one is the client's cap on the whole output and leaves the budget alone unless `reserve_answer` is
    set (Qwen4: keeps a quarter of `max_new`, 512..8192 tokens, so a client's `max_tokens` at or below the
    thinking budget still closes the thinking and leaves room for the answer).  Otherwise `soft` is the budget at
    which the reasoning is closed at its next sentence or line end, and `budget` the hard one THINK_GRACE tokens
    later (at most half the room the limit leaves after it; no room: no soft, #613)."""
    from serve.server import (THINK_GRACE, THINK_TINY_LIMIT)   # (it stays serve/server.py's; lazy: it imports this module)
    if max_new and int(max_new) <= THINK_TINY_LIMIT:
        reserve_floor = max(0, int(os.environ.get("SAGUARO_GLM_THINK_RESERVE", "1024") or 1024))
        reserve = max(int(max_new) // 4, min(reserve_floor, max(1, int(max_new) // 2)))
        return (max(1, min(budget, int(max_new) - reserve - forced)), None)
    if max_new and reserve_answer:
        reserve = min(max(int(max_new) // 4, 512), 8192)
        budget = max(1, min(budget, int(max_new) - reserve - forced))
    room = (int(max_new) - budget - forced) // 2 if max_new else THINK_GRACE
    grace = max(0, min(THINK_GRACE, room))
    return (budget + grace, budget) if grace > 0 else (budget, None)
