// src/ds4/ds4_mtp_passes.hpp - SAGUARO_DS4_MTP_PASSES's pass grouping (default off): the host-side rules of a
// --parallel round's DSpark drafts running in grouped passes over the drafting conversations, kept apart so they
// can be tested without a GPU (unit test: tests/ds4_mtp_passes_test.cpp).  The runner half is Model::draft_multi
// (ds4_model.cu) - one drafter pass over the pass's conversations' blocks - which this port never changes.
//
// QFN drafts every batch slot's MTP window in shared passes instead of one drafter call per slot
// (engines/qfn's SAGUARO_MTP_DRAFT_PASSES; the reference's rules are ref/mtp_pass.hpp, quoted in
// REPORT-ds4-mtp-passes.md): a round of S slots reads the draft layer's weights S times per draft step on the
// per-slot path, so the passes run the layer's rest for all slots' rows in one graph per draft step.  DS4's
// DSpark block drafter already batches - Model::draft_multi runs the n conversations' blocks in one pass where
// they fit one (can_draft_multi's window rule: n * T <= kWin rows and n * (T + 1) <= kWin + 2 token-ring ints) -
// but a round with more drafting conversations than one pass holds (four, with the block's 5 rows in the window's
// 16) drafts none at all today (ds4_main.cpp's measured verdict: "a drafter pass each cost more than their drafts
// won, so a token of each").  The switch gathers those rounds' drafting conversations into balanced passes of a
// size one pass holds - one Model::draft_multi per pass - so every drafting conversation's round drafts in a
// batched pass instead of the round's drafts being dropped.  A pass of one is never launched (the same measured
// verdict on per-slot drafter passes at several chats): its conversation takes the round's plain token.
//
// The drafts are the per-slot path's exactly - draft_multi's own contract ("one conversation drafts exactly as
// before", ds4_model.cu) - and the verification is untouched (verify_multi takes each draft as a point), so the
// switch moves which rounds draft and in how many launches only; the tokens verify keeps stay the model's own.
// The per-conversation refusals (a conversation near its context's end, can_draft_multi's own checks) stay the
// model's: a pass whose members the model refuses drops them to the round's plain token, as the whole round's
// drafts drop today.
#pragma once

#include <algorithm>
#include <cstdlib>
#include <vector>

namespace maya::ds4 {

/// The switch's reading: SAGUARO_DS4_MTP_PASSES=1 on, any other value or unset off (QFN's SAGUARO_MTP_DRAFT_PASSES's).
inline bool mtp_passes_env(const char* value) { return value != nullptr && std::atoi(value) == 1; }

/// The window's rows a drafter pass's blocks fill at most (kWin in ds4_kernels.cuh - the copy ds4_win_shared.hpp
/// keeps the same way).  A stale copy degrades safely: a pass the model's own can_draft_multi then refuses drops
/// to the plain token, it never mis-drafts.
constexpr int kMtpPassWin = 16;

/// Why a round will not run in passes (kMtpPassYes: it will) - QFN's mtp_pass_no's shape (ref/mtp_pass.hpp):
/// the counts and the per-pass size are the rules below; the model's own per-conversation refusals are the
/// runner's (can_draft_multi inside Model::draft_multi), not this header's.
enum MtpPassNo { kMtpPassYes = 0, kMtpPassTooFew, kMtpPassNoRoom };

/// The round's shape rule: fewer than two drafting conversations (one drafts alone on its own graphs, as QFN's
/// lone slot does), or a pass that cannot hold two blocks (the block alone does not fit the window's rows, or
/// two do not - a per-slot launch is what the measured verdict at several chats refuses).
inline int mtp_pass_no(int nd, int per_pass) {
    if (nd < 2) return kMtpPassTooFew;
    if (per_pass < 2) return kMtpPassNoRoom;
    return kMtpPassYes;
}

/// How many conversations' blocks fit one drafter pass: can_draft_multi's window rule (ds4_model.cu) at its
/// largest - the most n with n * T <= win rows and n * (T + 1) <= win + 2 token-ring ints - and 0 when one
/// block alone does not fit (T < 1, or T past the window's rows).
inline int mtp_pass_group_size(int T, int win = kMtpPassWin) {
    if (T < 1 || T > win) return 0;
    int n = 0;
    while ((n + 1) * T <= win && (n + 1) * (T + 1) <= win + 2) ++n;
    return n;
}

/// One round's pass plan: passes false - the round drafts as it does without the switch (fewer than two
/// drafting conversations, no pass size, or the conversations already fit one pass and the model's own gate
/// decides them); passes true - the plan's sizes are the passes' member counts, contiguous and in the round's
/// drafting order (the first pass the first sizes[0] conversations, and so on).
struct MtpPassPlan {
    bool passes = false;
    int per_pass = 0;
    std::vector<int> sizes;
};

/// The plan of a round with `nd` drafting conversations and a block of `T` rows: the passes are the balanced
/// contiguous split of the conversations into as many passes as one pass's size allows (ceil(nd / per_pass) of
/// them, the sizes differing by at most one) - the fewest passes that carry every drafting conversation, QFN's
/// "one graph per draft step over all the participants' rows" at the window's bound.  A size of one (only
/// reachable at per_pass == 2, an odd round of three or more) is no pass: the wiring drops that conversation to
/// the round's plain token rather than launch a drafter pass for one (the measured verdict above).
inline MtpPassPlan mtp_pass_plan(int T, int nd, int win = kMtpPassWin) {
    MtpPassPlan p;
    p.per_pass = mtp_pass_group_size(T, win);
    if (mtp_pass_no(nd, p.per_pass) != kMtpPassYes) return p;
    if (nd <= p.per_pass) return p;   // (the conversations fit one pass: the model's own gate decides them, no grouping)
    p.passes = true;
    const int np = (nd + p.per_pass - 1) / p.per_pass;
    const int base = nd / np, rem = nd % np;
    p.sizes.reserve((size_t) np);
    for (int g = 0; g < np; ++g) p.sizes.push_back(base + (g < rem ? 1 : 0));
    return p;
}

}  // namespace maya::ds4
