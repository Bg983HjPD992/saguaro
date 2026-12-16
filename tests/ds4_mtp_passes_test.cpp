// tests/ds4_mtp_passes_test.cpp - SAGUARO_DS4_MTP_PASSES's pass grouping (src/ds4/ds4_mtp_passes.hpp): which
// --parallel rounds gather their drafting conversations into grouped DSpark drafter passes, the per-pass size
// against the model's own window rule, and the plan's invariants.  CPU only, no GPU and no CUDA toolkit: the
// rules are the port's own arithmetic - QFN's SAGUARO_MTP_DRAFT_PASSES host rules (ref/mtp_pass.hpp) at DS4's
// block-drafter shape - checked here against can_draft_multi's window rule (ds4_model.cu) and the round shapes
// the serve loop's multi branch produces (ds4_main.cpp).
#include "../src/ds4/ds4_mtp_passes.hpp"

#include <cstdio>
#include <numeric>

namespace {
int fails = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::fprintf(stderr, "FAIL: %s\n", what);
        ++fails;
    }
}

using maya::ds4::kMtpPassWin;
using maya::ds4::mtp_pass_group_size;
using maya::ds4::mtp_pass_no;
using maya::ds4::mtp_pass_plan;
using maya::ds4::mtp_passes_env;
using maya::ds4::MtpPassNo;

// the switch's reading: SAGUARO_DS4_MTP_PASSES=1 on, any other value or unset off (QFN's switch's)
void the_switch() {
    check(mtp_passes_env("1"), "=1: on");
    check(!mtp_passes_env("0") && !mtp_passes_env("2") && !mtp_passes_env("") && !mtp_passes_env(nullptr),
          "any other value or unset: off (default)");
}

// the per-pass size is can_draft_multi's window rule at its largest (ds4_model.cu: n * T <= kWin rows and
// n * (T + 1) <= kWin + 2 token-ring ints): the rule holds for every n up to the size and fails past it
void the_window_rule(int T, int win) {
    const int per = mtp_pass_group_size(T, win);
    bool holds = true, fails_past = true;
    for (int n = 1; n <= per; ++n)
        if (!(n * T <= win && n * (T + 1) <= win + 2)) holds = false;
    if (per >= 1 && !(per * T <= win && per * (T + 1) <= win + 2)) fails_past = false;
    if (per + 1 <= win + 2 && (per + 1) * T <= win && (per + 1) * (T + 1) <= win + 2) fails_past = false;
    check(holds, "every n up to the size fits the window rule");
    check(fails_past, "the size is the largest the window rule holds");
}

void the_group_size() {
    // DeepSeek-V4.1 Flash's block (dspark_block_size 5) in the window's 16 rows: three conversations a pass
    // (3 * 5 = 15 rows, 3 * 6 = 18 ring ints), four never (20 rows past 16, 24 ints past 18) - the 4-chat
    // round's shape
    check(mtp_pass_group_size(5) == 3, "the block's 5 rows: three conversations a pass");
    check(mtp_pass_group_size(5, 16) == 3, "the same at the window's rows");
    check(mtp_pass_group_size(4) == 3 && mtp_pass_group_size(3) == 4 && mtp_pass_group_size(2) == 6 &&
              mtp_pass_group_size(1) == 9,
          "smaller blocks: more a pass - the ring ints bind first (3 * 4 = 12 rows, 3 * 5 = 15 ints, 4 * 5 = 20; "
          "4 * 3 = 12, 4 * 4 = 16, 5 * 4 = 20; 6 * 2 = 12, 6 * 3 = 18; 9 * 1 = 9, 9 * 2 = 18, 10 * 2 = 20)");
    check(mtp_pass_group_size(7) == 2 && mtp_pass_group_size(8) == 2, "a 7- or 8-row block: two (2 * 8 = 16)");
    check(mtp_pass_group_size(16) == 1, "a 16-row block: one alone (17 ring ints fit, two never)");
    check(mtp_pass_group_size(17) == 0 && mtp_pass_group_size(0) == 0 && mtp_pass_group_size(-1) == 0,
          "a block past the window's rows, or none: no pass");
    // the rule against can_draft_multi's window term, every block shape up to the window's rows
    for (int T = 1; T <= kMtpPassWin; ++T) the_window_rule(T, kMtpPassWin);
    the_window_rule(5, 32);   // a wider window's rule (the same arithmetic at another bound)
}

// the round's shape rule (QFN's mtp_pass_no's shape): one conversation drafts alone on its own graphs, a pass
// that cannot hold two blocks is no pass
void the_shape_rule() {
    check(mtp_pass_no(1, 3) == MtpPassNo::kMtpPassTooFew, "one drafting conversation: too few");
    check(mtp_pass_no(0, 3) == MtpPassNo::kMtpPassTooFew, "none: too few");
    check(mtp_pass_no(4, 0) == MtpPassNo::kMtpPassNoRoom && mtp_pass_no(4, 1) == MtpPassNo::kMtpPassNoRoom,
          "a pass that holds none or one block: no room");
    check(mtp_pass_no(4, 3) == MtpPassNo::kMtpPassYes && mtp_pass_no(2, 2) == MtpPassNo::kMtpPassYes,
          "two or more conversations, a pass holding two or more: yes");
}

// the plan: the balanced contiguous split into as few passes as the per-pass size allows; the rounds that
// already fit one pass, or draft alone, keep today's behavior
void the_plan() {
    // the 4-chat round with the block's 5 rows: two passes of two - every drafting conversation drafts, in
    // batched passes (today: none drafts)
    maya::ds4::MtpPassPlan p = mtp_pass_plan(5, 4);
    check(p.passes && p.per_pass == 3 && p.sizes.size() == 2 && p.sizes[0] == 2 && p.sizes[1] == 2,
          "four drafting conversations, three a pass: two passes of two");
    // five: three and two - the fewest passes carrying every conversation
    p = mtp_pass_plan(5, 5);
    check(p.passes && p.sizes.size() == 2 && p.sizes[0] == 3 && p.sizes[1] == 2, "five: three and two");
    // seven: three, two, two
    p = mtp_pass_plan(5, 7);
    check(p.passes && p.sizes.size() == 3 && p.sizes[0] == 3 && p.sizes[1] == 2 && p.sizes[2] == 2,
          "seven: three, two, two");
    // ten: three, three, two, two
    p = mtp_pass_plan(5, 10);
    check(p.passes && p.sizes.size() == 4 && p.sizes[0] == 3 && p.sizes[1] == 3 && p.sizes[2] == 2 &&
              p.sizes[3] == 2,
          "ten: three, three, two, two");
    // the rounds that fit one pass, or draft alone: no grouping (the model's own gate decides them)
    check(!mtp_pass_plan(5, 3).passes, "three fit one pass: no grouping");
    check(!mtp_pass_plan(5, 2).passes && !mtp_pass_plan(5, 1).passes && !mtp_pass_plan(5, 0).passes,
          "two, one or none: no grouping");
    check(!mtp_pass_plan(5, 3, 16).passes, "the same at the window's rows");
    // no pass size: no grouping (a 17-row block fits no pass, however many conversations)
    check(!mtp_pass_plan(17, 8).passes, "a block past the window: no grouping");
    // an 8-row block (two a pass) with three conversations: two and one - the one is no pass, the wiring drops
    // it to the round's plain token rather than launch a drafter pass for one
    p = mtp_pass_plan(8, 3);
    check(p.passes && p.per_pass == 2 && p.sizes.size() == 2 && p.sizes[0] == 2 && p.sizes[1] == 1,
          "an 8-row block, three conversations: two and one");
    // a size of one never appears where a pass holds three or more (per_pass >= 3 keeps every size at two or more)
    for (int T = 3; T <= kMtpPassWin; ++T)
        for (int nd = 1; nd <= 16; ++nd) {
            const maya::ds4::MtpPassPlan q = mtp_pass_plan(T, nd);
            if (!q.passes || q.per_pass < 3) continue;
            for (int s : q.sizes)
                if (s < 2) { check(false, "per_pass >= 3 never yields a pass of one"); return; }
        }
    check(true, "per_pass >= 3 never yields a pass of one");
}

// the grouping the wiring runs: the plan's sizes slice the round's drafting list into contiguous passes - every
// conversation in exactly one pass, the passes in the round's order
void the_grouping() {
    const int T = 5, nd = 9;   // nine drafting conversations: three, three, three
    const maya::ds4::MtpPassPlan p = mtp_pass_plan(T, nd);
    check(p.passes && p.sizes.size() == 3, "nine: three passes");
    std::vector<int> at(nd, -1);   // the pass each conversation lands in (-1: none)
    int g = 0, start = 0;
    for (int s : p.sizes) {
        for (int i = start; i < start + s; ++i) at[(size_t) i] = g;
        start += s;
        ++g;
    }
    check(start == nd, "the passes cover the round's drafting list");
    bool ordered = true;
    for (int i = 1; i < nd; ++i)
        if (at[(size_t) i] < at[(size_t) i - 1]) ordered = false;
    check(ordered, "the passes are contiguous and in the round's order");
    int full = 0;
    for (int i = 0; i < nd; ++i)
        if (at[(size_t) i] >= 0) ++full;
    check(full == nd, "every drafting conversation lands in a pass (the 4-chat loss's shape: none is left out)");
    // the dropped size of one: its conversation is the only one left out, and the rest still cover
    const maya::ds4::MtpPassPlan q = mtp_pass_plan(8, 3);   // an 8-row block: two and one
    int dropped = 0, covered = 0;
    for (int i = 0; i < 2; ++i)
        if (q.sizes[(size_t) i] >= 2) covered += q.sizes[(size_t) i];
    for (int s : q.sizes)
        if (s < 2) dropped += s;
    check(covered + dropped == 3 && dropped == 1, "the one's conversation drops, the two's drafts");
}

// the invariants over every shape: the sizes sum to the conversations, each is within the per-pass size, the
// split is balanced (the sizes differ by at most one), and the passes are the fewest the size allows
void the_invariants() {
    for (int T = 1; T <= 20; ++T)
        for (int nd = 1; nd <= 24; ++nd) {
            const maya::ds4::MtpPassPlan p = mtp_pass_plan(T, nd);
            if (!p.passes) {
                // no grouping exactly when the round fits one pass, drafts alone, or no pass holds two
                const int per = mtp_pass_group_size(T);
                if (!(nd < 2 || per < 2 || nd <= per)) { check(false, "no grouping only where the rules refuse"); return; }
                continue;
            }
            const int per = p.per_pass;
            const int sum = std::accumulate(p.sizes.begin(), p.sizes.end(), 0);
            if (sum != nd) { check(false, "the sizes sum to the conversations"); return; }
            int lo = p.sizes[0], hi = p.sizes[0];
            for (int s : p.sizes) {
                if (s < 1 || s > per) { check(false, "every size within the per-pass size"); return; }
                lo = std::min(lo, s);
                hi = std::max(hi, s);
            }
            if (hi - lo > 1) { check(false, "the split is balanced"); return; }
            const int np = (nd + per - 1) / per;
            if ((int) p.sizes.size() != np) { check(false, "the fewest passes the size allows"); return; }
        }
    check(true, "the invariants hold over every block and round shape");
}
}  // namespace

int main() {
    the_switch();
    the_group_size();
    the_shape_rule();
    the_plan();
    the_grouping();
    the_invariants();
    std::printf("ds4_mtp_passes_test: %s\n", fails == 0 ? "all passed" : "FAILED");
    return fails == 0 ? 0 : 1;
}
