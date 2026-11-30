// ds4_park_test: the parked conversations' buffer pool and the thread that lets a park land, CPU only - a fake copy
// (a thread that writes the buffer and reports done when told) stands in for the GPU runtime, so the one rule the
// pool exists for can be pinned without a card: bytes a copy or a writer may still touch are never handed to the
// next park, never freed, never unpinned.  Beside it: the size classes a conversation keeps its buffer across
// (nothing allocated on the hot path), the cap that decides what the pool keeps on hand, a park bigger than the cap,
// a pin that fails, trim() giving the idle ones back, and ParkMover's order (a park applied before the spill of
// what it parked) and flush().
#include "../src/ds4/ds4_park.hpp"

#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <mutex>
#include <thread>
#include <vector>

using maya::ds4::ParkMover;
using maya::ds4::ParkPool;

namespace {

int failures = 0;
#define EXPECT(c)                                                                \
    do {                                                                         \
        if (!(c)) {                                                              \
            std::fprintf(stderr, "FAILED %s:%d: %s\n", __FILE__, __LINE__, #c); \
            ++failures;                                                          \
        }                                                                        \
    } while (0)

constexpr size_t MB = (size_t) 1 << 20;

// a park's byte count that lands in a class of its own (8 MB classes: 12 MB -> 16 MB)
ParkPool::Buf* take(ParkPool& p, size_t n) {
    ParkPool::Buf* b = p.acquire(n);
    EXPECT(b != nullptr && b->p != nullptr && b->cap >= n && b->size == n && b->holds == 0);
    return b;
}

// a buffer is used once and back: the next park of the same class gets the very same bytes, and nothing was
// allocated for it - the hot path's "no allocation per park"
void reused_across_parks() {
    ParkPool p(64 * MB);
    ParkPool::Buf* a = take(p, 12 * MB);
    EXPECT(p.allocations() == 1);
    EXPECT(a->cap == 16 * MB && !a->pinned);
    std::memset(a->p, 0x5A, a->cap);
    a->size = 12 * MB;
    p.release(a);
    EXPECT(p.retained() == 16 * MB && p.idle_bytes() == 16 * MB && p.frees() == 0);
    ParkPool::Buf* b = take(p, 13 * MB);   // (grown a little between parks: the same buffer, not a new one)
    EXPECT(b == a && b->p == a->p && b->cap == 16 * MB);
    EXPECT(p.allocations() == 1);
    EXPECT(((const uint8_t*) b->p)[0] == 0x5A);   // (its bytes were never given away, so never zeroed or remapped)
    p.release(b);
}

// the idle buffer whose class fits with the least room to spare, whatever order they came back in
void least_waste_first() {
    ParkPool p(64 * MB);
    ParkPool::Buf* small = take(p, 1 * MB);    // 8 MB class
    ParkPool::Buf* big = take(p, 20 * MB);     // 32 MB class
    EXPECT(small->cap == 8 * MB && big->cap == 32 * MB && small != big);
    EXPECT(p.allocations() == 2);
    p.release(big);
    p.release(small);
    ParkPool::Buf* a = take(p, 1 * MB);
    ParkPool::Buf* b = take(p, 9 * MB);        // (too big for the 8 MB class: the 32 MB one, the only one left)
    EXPECT(a == small && b == big);
    p.release(a);
    p.release(b);
    ParkPool::Buf* c = take(p, 4 * MB);        // (the 8 MB class again: the least room to spare)
    EXPECT(c == small);
    p.release(c);
}

// the point of the whole file: while a copy is in flight the buffer is neither reused, freed, nor unpinned
void held_while_a_copy_is_pending() {
    ParkPool p(64 * MB);
    ParkPool::Buf* a = take(p, 12 * MB);
    p.hold(a);   // (the copies were queued before this returns: nothing can report in first)
    p.release(a);
    EXPECT(p.idle_bytes() == 0);          // (not on the free list: a copy may still write it)
    EXPECT(p.frees() == 0);               // ... and not freed either
    EXPECT(p.retained() == 16 * MB);
    ParkPool::Buf* b = take(p, 12 * MB);  // (the next park must not be handed these bytes)
    EXPECT(b != a && b->p != a->p);
    EXPECT(p.allocations() == 2);
    EXPECT(p.frees() == 0);
    std::memset(b->p, 0, b->cap);         // (a park writing its own bytes: the parked one must not feel it)
    p.copy_done(a);                       // (the copy landed: only now is the buffer somebody else's again)
    EXPECT(p.idle_bytes() == 16 * MB);
    EXPECT(p.frees() == 0 && p.allocations() == 2);
    p.release(b);
    ParkPool::Buf* c = take(p, 12 * MB);  // (and it is reused, not allocated again)
    EXPECT(c == a || c == b);
    EXPECT(p.allocations() == 2);
}

// two holds, one per reason: the copies and the writer of the spill out of the same buffer
void held_by_both_the_copy_and_the_writer() {
    ParkPool p(64 * MB);
    ParkPool::Buf* a = take(p, 4 * MB);
    p.hold(a);          // (the park's copies)
    p.hold(a);          // (and the thread that writes them to the folder)
    p.release(a);
    p.copy_done(a);     // (the copies landed: the writer is still reading)
    EXPECT(p.idle_bytes() == 0 && p.frees() == 0);
    ParkPool::Buf* b = take(p, 4 * MB);
    EXPECT(b != a);
    p.copy_done(a);     // (the write is over too)
    EXPECT(p.idle_bytes() == 8 * MB && p.frees() == 0);
    p.release(b);
}

// the cap is what the pool keeps on hand: the first buffer back is kept, the ones past the cap are given back
void cap_bounds_what_is_kept() {
    ParkPool pool(10 * MB);   // (one 8 MB class fits under it, a second does not)
    ParkPool::Buf* a = take(pool, 4 * MB), *b = take(pool, 4 * MB);   // (both parks live at once)
    EXPECT(pool.retained() == 0 && pool.idle_bytes() == 0);           // (handed out: nothing kept on hand)
    pool.release(a);
    EXPECT(pool.retained() == 8 * MB && pool.idle_bytes() == 8 * MB && pool.frees() == 0);
    pool.release(b);
    EXPECT(pool.frees() == 1 && pool.retained() == 8 * MB && pool.idle_bytes() == 8 * MB);
    // a park bigger than the cap: a buffer of its own, and it is not kept afterwards
    ParkPool::Buf* c = take(pool, 40 * MB);
    EXPECT(c->cap == 64 * MB && c->cap > pool.cap());
    EXPECT(pool.retained() == 8 * MB);   // (handed out: the cap counts what it holds on to, not what it gave away)
    pool.release(c);
    EXPECT(pool.frees() == 2 && pool.retained() == 8 * MB);
    // and the same cap lets a second conversation's park have a buffer of its own while the first is parked
    ParkPool::Buf* d = take(pool, 4 * MB), *e = take(pool, 4 * MB);
    EXPECT(d != e && d->p != e->p);
    pool.release(d);
    pool.release(e);
    EXPECT(pool.idle_bytes() == 8 * MB);
}

// pinned when the pool can pin and the park is inside the cap; plain when it cannot, and unpinned when it goes
struct Pins {
    static std::atomic<int> pinned, unpinned, fail;
    static bool pin(void** p, size_t bytes) {
        if (fail.load() > 0) {
            fail.fetch_sub(1);
            return false;
        }
        pinned.fetch_add(1);
        *p = std::malloc(bytes);
        return *p != nullptr;
    }
    static void unpin(void* p) {
        unpinned.fetch_add(1);
        std::free(p);
    }
};
std::atomic<int> Pins::pinned{0}, Pins::unpinned{0}, Pins::fail{0};

void pinned_inside_the_cap() {
    Pins::pinned = Pins::unpinned = 0;
    ParkPool p(64 * MB, &Pins::pin, &Pins::unpin);
    ParkPool::Buf* a = take(p, 4 * MB);
    EXPECT(a->pinned && Pins::pinned.load() == 1);
    ParkPool::Buf* b = take(p, 100 * MB);   // (over the cap: not worth pinning, and not kept either)
    EXPECT(!b->pinned && Pins::pinned.load() == 1);
    p.release(a);
    p.release(b);
    EXPECT(Pins::unpinned.load() == 0);      // (b was plain memory: given back with a free; a is idle, still pinned)
    EXPECT(p.retained() == 8 * MB);
    p.trim();
    EXPECT(Pins::unpinned.load() == 1 && p.retained() == 0);
    Pins::fail = 1;                          // (the runtime is out of pinned room: the park still gets its buffer)
    ParkPool::Buf* c = take(p, 4 * MB);
    EXPECT(!c->pinned && c->p != nullptr);
    p.release(c);
    EXPECT(Pins::unpinned.load() == 1);      // (plain memory: nothing to unpin, and the pool keeps it for the next park)
    // page-locked RAM cannot be swapped out, so the cap bounds what is locked - the buffers handed out included
    Pins::pinned = Pins::unpinned = 0;
    ParkPool tight(16 * MB, &Pins::pin, &Pins::unpin);
    ParkPool::Buf* x = take(tight, 4 * MB), *y = take(tight, 4 * MB), *z = take(tight, 4 * MB);
    EXPECT(x->pinned && y->pinned && !z->pinned);
    EXPECT(Pins::pinned.load() == 2 && tight.pinned() == 16 * MB);   // (the third would have locked 24 MB)
    tight.release(x);
    tight.release(y);
    tight.release(z);
    EXPECT(tight.retained() == 16 * MB);   // (the two pinned ones are kept; the plain one was over the cap)
    tight.trim();
    EXPECT(tight.pinned() == 0 && Pins::unpinned.load() == 2);
}

// a buffer trimmed away is only given back when no copy is on it
void trim_waits_for_the_copies() {
    ParkPool p(64 * MB);
    ParkPool::Buf* a = take(p, 4 * MB), *b = take(p, 4 * MB);
    p.hold(a);
    p.release(a);
    p.release(b);
    p.trim();
    EXPECT(p.idle_bytes() == 0 && p.retained() == 8 * MB && p.frees() == 1);   // (b's memory went; a's could not)
    p.copy_done(a);   // (it had been released, so this is where it goes: idle, the cap has room)
    EXPECT(p.idle_bytes() == 8 * MB && p.frees() == 1);
}

// the park and its spill end to end, with the copy faked on a thread of its own: the mover waits for it, the pool
// keeps the bytes to itself meanwhile, and the buffer comes back for the next conversation
void park_then_spill_with_a_fake_copy() {
    ParkPool pool(64 * MB);
    ParkMover mover;
    std::atomic<int> landed{0};
    auto park_once = [&](int n, int tag) -> ParkPool::Buf* {
        ParkPool::Buf* b = take(pool, (size_t) n);
        pool.hold(b);   // (the queued device->host copy)
        mover.push([&landed, &pool, b, tag, n] {
            std::this_thread::sleep_for(std::chrono::milliseconds(2));   // (the card taking its time)
            for (size_t i = 0; i < (size_t) n; ++i) b->p[i] = (uint8_t) (tag * 7 + (int) i);
            pool.copy_done(b);
            landed.fetch_add(1);
            return true;
        });
        return b;
    };
    ParkPool::Buf* a = park_once(3 * MB, 1);
    ParkPool::Buf* b = park_once(3 * MB, 2);   // (a second conversation parked beside the first's copy)
    EXPECT(a != b && a->p != b->p);         // ... so it needed a buffer of its own, not the parked one's
    const size_t allocs = pool.allocations();
    EXPECT(allocs == 2);
    mover.flush();
    EXPECT(landed.load() == 2);
    for (size_t i = 0; i < 3 * MB; ++i) EXPECT(a->p[i] == (uint8_t) (7 + i) && b->p[i] == (uint8_t) (14 + i));
    // both conversations are still parked: the pool has handed both buffers out and holds on to neither
    EXPECT(pool.idle_bytes() == 0 && pool.frees() == 0);
    pool.release(a);
    pool.release(b);
    EXPECT(pool.retained() == 16 * MB && pool.idle_bytes() == 16 * MB && pool.frees() == 0);
    ParkPool::Buf* c = take(pool, 3 * MB);  // (the next park reuses one of them: no new allocation)
    EXPECT((c == a || c == b) && pool.allocations() == allocs);
    pool.release(c);
}

// jobs run in push order and finish in it, so a park is always applied before the spill of what it parked
void mover_runs_in_order_and_reports() {
    ParkMover m;
    std::vector<int> ran;
    std::mutex mu;
    for (int i = 0; i < 8; ++i)
        m.push([&, i] {
            std::lock_guard<std::mutex> lk(mu);
            ran.push_back(i);
            return i != 3;   // (one of them fails: the queue still goes on behind it)
        });
    m.flush();
    EXPECT(ran.size() == 8);
    for (size_t i = 0; i < ran.size(); ++i) EXPECT(ran[i] == (int) i);
    EXPECT(m.queued() == 8);   // (flush waits what ran, it does not empty the queue: the pusher applies it)
    bool ok = true;
    uint64_t id = 0;
    std::vector<uint64_t> ids;
    std::vector<bool> oks;
    while (m.front_done(id, ok)) {
        ids.push_back(id);
        oks.push_back(ok);
        m.pop_front();
    }
    EXPECT(ids.size() == 8 && m.queued() == 0);
    for (size_t i = 0; i < ids.size(); ++i) EXPECT(ids[i] == i + 1);
    for (size_t i = 0; i < oks.size(); ++i) EXPECT(oks[i] == (i != 3));
    EXPECT(!m.front_done(id, ok));
}

// the serve thread's side of the bargain: it never waits for the mover - a park handed over is handed over
void mover_does_not_hold_the_pusher() {
    ParkMover m;
    std::atomic<bool> go{false}, in{false};
    const auto t0 = std::chrono::steady_clock::now();
    m.push([&] {
        in.store(true);
        while (!go.load()) std::this_thread::sleep_for(std::chrono::milliseconds(1));
        return true;
    });
    while (!in.load()) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    m.push([] { return true; });   // (behind a job that will not finish for a while)
    for (int i = 0; i < 20; ++i) {
        uint64_t id = 0;
        bool ok = false;
        EXPECT(!m.front_done(id, ok));   // (nothing applied yet, and the pusher is not stuck)
    }
    EXPECT(std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count() < 5.0);
    go.store(true);
    m.flush();
    uint64_t id = 0;
    bool ok = false;
    size_t n = 0;
    while (m.front_done(id, ok)) {
        ++n;
        m.pop_front();
    }
    EXPECT(n == 2 && ok);
}

}  // namespace

int main() {
    reused_across_parks();
    least_waste_first();
    held_while_a_copy_is_pending();
    held_by_both_the_copy_and_the_writer();
    cap_bounds_what_is_kept();
    pinned_inside_the_cap();
    trim_waits_for_the_copies();
    park_then_spill_with_a_fake_copy();
    mover_runs_in_order_and_reports();
    mover_does_not_hold_the_pusher();
    if (failures) {
        std::fprintf(stderr, "ds4_park_test: %d FAILED\n", failures);
        return 1;
    }
    std::printf("ds4_park_test: all passed\n");
    return 0;
}
