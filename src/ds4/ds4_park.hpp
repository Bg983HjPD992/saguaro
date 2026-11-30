// src/ds4/ds4_park.hpp - the parked conversations' bytes: one pool, sized once, reused from park to park, and the one
/// worker thread that lets a park land while the serve loop goes on decoding.  No GPU runtime here: a buffer a queued
/// copy may still touch is held by count (hold()/copy_done()), so a fake copy can drive the whole thing (tests/
/// ds4_park_test.cpp), and the engine hands the pinning down as two function pointers (cudaHostAlloc / cudaFreeHost
/// in ds4_main.cpp) - the same shape IoQueue's device jobs have (ds4_pool.hpp).
///
/// The rule the counts exist for (P125z2's host-memory lesson, the other engines' work): memory a queued copy - or a
/// queued writer of it, the spill to the folder - may still read or write is never handed to the next park, and never
/// freed or unregistered, until it reports done.  A buffer with holds > 0 is therefore neither idle nor freeable:
/// release() only defers it, and copy_done() is what makes it reusable - so the free list can only ever hold buffers
/// nothing is still working on.
#pragma once

#include <algorithm>
#include <condition_variable>
#include <cstdint>
#include <cstdlib>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>

namespace maya::ds4 {

/// A park's bytes, from a pool whose cap is decided once (from the engine's RAM budget).  Sizes are rounded to a
/// power-of-two class, so a conversation that grows a little between parks keeps the buffer it already has: the hot
/// path allocates once a size class, not once a park.  The cap is what the pool keeps *on hand* - the buffers it is
/// holding for the next park - and does not count the ones it has handed out: a parked conversation owns its buffer
/// for as long as its bytes stay in RAM, and the engine caps those by its own budget.  A park bigger than the cap
/// gets a buffer of its own, which is freed when the park is done with it rather than kept: the cap is what the pool
/// holds on to, not what a single conversation may need.
class ParkPool {
public:
    /// Pin / unpin `bytes` of host memory the GPU may write asynchronously (page-locked, or a cudaMemcpyAsync
    /// device->host copy is not asynchronous at all).  null: plain malloc / free - the bytes are still pooled and
    /// still held against pending copies, only the overlap is the engine's problem.
    using Pin = bool (*)(void** p, size_t bytes);
    using Unpin = void (*)(void* p);

    static constexpr size_t kMinClass = (size_t) 8 << 20;   // (8 MB: below it the parks are all the same size anyway)

    struct Buf {
        uint8_t* p = nullptr;
        size_t cap = 0;     // the bytes it owns: its size class, never shrunk
        size_t size = 0;    // the bytes of the park it was taken for
        bool pinned = false;
        int holds = 0;      // the copies (and writers) that may still read or write p
        int state = 0;      // 0: handed out, 1: idle (reusable), 2: released with copies still in flight
    };

    explicit ParkPool(size_t cap_bytes, Pin pin = nullptr, Unpin unpin = nullptr)
        : cap_bytes_(cap_bytes), pin_(pin), unpin_(unpin) {}
    ~ParkPool() {
        for (Buf* b : all_) free_mem(*b);
    }
    ParkPool(const ParkPool&) = delete;
    ParkPool& operator=(const ParkPool&) = delete;

    /// A buffer for a park of `n` bytes: the idle one whose class fits it with the least room to spare, else a new
    /// one of that class.  It is pinned when the pool can pin and the pool's *pinned* total stays inside the cap
    /// then - page-locked RAM cannot be swapped out, so the cap bounds what is locked, buffers handed out included;
    /// past it the bytes are plain memory, still pooled and still held against pending copies, only a queued
    /// device->host copy into them is not asynchronous.  null: nothing was to be had - the caller falls back to
    /// allocating, or to doing the copy itself.  `size` is set to n; the park writes that many bytes and says so if
    /// it turns out to be fewer.
    Buf* acquire(size_t n) {
        std::lock_guard<std::mutex> lk(mu_);
        if (n == 0) return nullptr;
        Buf* best = nullptr;
        for (Buf* b : idle_)
            if (b->cap >= n && (best == nullptr || b->cap < best->cap)) best = b;
        if (best != nullptr) {
            idle_.erase(std::find(idle_.begin(), idle_.end(), best));
            best->state = 0;
            best->size = n;
            return best;
        }
        const size_t cls = cls_of(n);
        const bool pin_it = pin_ != nullptr && pinned_ + cls <= cap_bytes_;
        Buf* b = make(cls, pin_it);
        if (b == nullptr && cls != n) b = make(n, pin_it && n <= cap_bytes_);   // (the class too big: exact)
        if (b == nullptr) return nullptr;
        b->size = n;
        all_.push_back(b);
        ++allocations_;
        return b;
    }

    /// Something was queued that may still read or write b's bytes - a device->host copy of the park, or the thread
    /// writing the spill out of it.  Call it before that work can possibly report in.
    void hold(Buf* b, int n = 1) {
        std::lock_guard<std::mutex> lk(mu_);
        b->holds += n;
    }

    /// One of them landed.  Any thread.  A buffer already released goes back to the pool - or is freed - only here,
    /// which is what keeps a copy in flight away from both.
    void copy_done(Buf* b, int n = 1) {
        std::lock_guard<std::mutex> lk(mu_);
        if (b->holds >= n) b->holds -= n;
        else b->holds = 0;
        if (b->state == 2 && b->holds == 0) settle(*b);
    }

    /// The park is done with the buffer (its bytes are where they belong, or the park failed).  With work still on it
    /// the return is only deferred: it stays out of the free list, and unpinned, until copy_done() reports it.
    void release(Buf* b) {
        std::lock_guard<std::mutex> lk(mu_);
        b->state = 2;
        if (b->holds == 0) settle(*b);
    }

    /// Give every idle buffer back (the engine's end: the pinned pages are worth returning while the process still
    /// has the runtime to unpin them with).  Buffers with copies in flight stay, as ever.
    void trim() {
        std::lock_guard<std::mutex> lk(mu_);
        for (size_t i = idle_.size(); i-- > 0;) {
            Buf* b = idle_[i];
            idle_.erase(idle_.begin() + (long) i);
            drop(b);
        }
    }

    size_t cap() const { return cap_bytes_; }
    size_t retained() const {   // (bytes the pool holds on to: idle, or deferred with copies in flight)
        std::lock_guard<std::mutex> lk(mu_);
        size_t t = 0;
        for (const Buf* b : all_)
            if (b->state != 0) t += b->cap;
        return t;
    }
    size_t idle_bytes() const {
        std::lock_guard<std::mutex> lk(mu_);
        size_t t = 0;
        for (const Buf* b : idle_) t += b->cap;
        return t;
    }
    size_t allocations() const {
        std::lock_guard<std::mutex> lk(mu_);
        return allocations_;
    }
    size_t frees() const {
        std::lock_guard<std::mutex> lk(mu_);
        return frees_;
    }
    size_t pinned() const {   // (the bytes it locked, handed out or kept: never more than the cap)
        std::lock_guard<std::mutex> lk(mu_);
        return pinned_;
    }

private:
    static size_t cls_of(size_t n) {
        size_t c = kMinClass;
        while (c < n && c <= ((size_t) 1) << 62) c <<= 1;
        return c;
    }
    Buf* make(size_t bytes, bool want_pin) {
        Buf* b = new Buf();
        b->cap = bytes;
        void* p = nullptr;
        if (want_pin && pin_ != nullptr && pin_(&p, bytes)) {
            b->p = (uint8_t*) p;
            b->pinned = true;
            pinned_ += bytes;
            return b;
        }
        p = std::malloc(bytes);
        if (p == nullptr) {
            delete b;
            return nullptr;
        }
        b->p = (uint8_t*) p;
        return b;
    }
    void free_mem(Buf& b) {
        if (b.p == nullptr) return;
        if (b.pinned && unpin_ != nullptr) {
            unpin_(b.p);
            if (pinned_ >= b.cap) pinned_ -= b.cap;
            else pinned_ = 0;
        } else std::free(b.p);
        b.p = nullptr;
        b.pinned = false;
    }
    // idle it if the cap still wants it, otherwise let it go (only reached with holds == 0)
    void settle(Buf& b) {
        size_t other = 0;   // (what the pool would keep beside this one: b itself is being settled)
        for (const Buf* x : all_)
            if (x != &b && x->state != 0) other += x->cap;
        const bool keep = b.cap <= cap_bytes_ && other + b.cap <= cap_bytes_;
        if (keep) {
            b.state = 1;
            idle_.push_back(const_cast<Buf*>(&b));
            return;
        }
        b.state = 0;   // (drop() erases the record)
        drop(const_cast<Buf*>(&b));
    }
    void drop(Buf* b) {
        free_mem(*b);
        ++frees_;
        all_.erase(std::find(all_.begin(), all_.end(), b));
        delete b;
    }

    size_t cap_bytes_;
    Pin pin_;
    Unpin unpin_;
    std::vector<Buf*> all_, idle_;
    size_t allocations_ = 0, frees_ = 0, pinned_ = 0;
    mutable std::mutex mu_;
};

/// One worker thread and a queue it works in push order: the serve loop hands a park over (wait the copies, write
/// the file if the slot spills) and goes on decoding the other conversations.  The pusher is the only thread that
/// applies a job's result - the worker never touches the engine's slot list - and it collects finished jobs in the
/// order they were pushed, so a conversation's park is always applied before the next one's.
class ParkMover {
public:
    /// The worker's run: false when it failed (a spill whose file did not get written).
    using Task = std::function<bool()>;

    // (start false: a queue with no worker - the engine that turns the feature off still holds one of these, and it
    //  must not spawn a thread for nothing; nothing can be pushed to it in that state)
    explicit ParkMover(bool start = true) {
        if (start) th_ = std::thread([this] { loop(); });
    }
    ~ParkMover() {
        {
            std::lock_guard<std::mutex> lk(mu_);
            quit_ = true;
        }
        cv_.notify_all();
        if (th_.joinable()) th_.join();
    }
    ParkMover(const ParkMover&) = delete;
    ParkMover& operator=(const ParkMover&) = delete;

    uint64_t push(Task t) {
        std::lock_guard<std::mutex> lk(mu_);
        const uint64_t id = ++last_id_;
        ++pushed_;
        auto it = std::make_shared<Item>();
        it->id = id;
        it->run = std::move(t);
        q_.push_back(it);
        cv_.notify_all();
        return id;
    }
    /// The oldest job, if it ran, with what it returned (false: nothing ran, or it is still going).  One job runs at
    /// a time in push order, so the front is finished before anything behind it is: apply them in this order.
    bool front_done(uint64_t& id, bool& ok) {
        std::lock_guard<std::mutex> lk(mu_);
        if (q_.empty() || !q_.front()->done) return false;
        id = q_.front()->id;
        ok = q_.front()->ok;
        return true;
    }
    void pop_front() {
        std::lock_guard<std::mutex> lk(mu_);
        if (!q_.empty()) q_.pop_front();
    }
    size_t queued() const {
        std::lock_guard<std::mutex> lk(mu_);
        return q_.size();
    }
    /// Every job pushed so far ran (the engine's end: nothing may be left writing when it exits).  The finished jobs
    /// stay in the queue for take_done() - flush() does not empty it, because the pusher applies them.
    void flush() {
        std::unique_lock<std::mutex> lk(mu_);
        cv_done_.wait(lk, [&] { return ran_ == pushed_; });
    }

private:
    // shared_ptr'd, because the pusher pops a finished job from the front whenever it likes and the worker may still
    // be on its way through it
    struct Item {
        uint64_t id = 0;
        Task run;
        bool started = false, done = false, ok = false;
    };
    void loop() {
        for (;;) {
            std::shared_ptr<Item> it;
            {
                std::unique_lock<std::mutex> lk(mu_);
                // (the oldest job not started yet - which is not necessarily the front one: a finished job waits
                //  there for the pusher to apply it, and must not hold up the jobs behind it)
                cv_.wait(lk, [&] {
                    if (quit_) return true;
                    for (const auto& x : q_)
                        if (!x->started) return true;
                    return false;
                });
                if (quit_) return;
                for (const auto& x : q_)
                    if (!x->started) {
                        it = x;
                        break;
                    }
                if (!it) continue;
                it->started = true;
            }
            const bool ok = it->run ? it->run() : true;   // (outside the lock: it waits the GPU and writes files)
            {
                std::lock_guard<std::mutex> lk(mu_);
                it->done = true;
                it->ok = ok;
                ++ran_;
            }
            cv_done_.notify_all();
        }
    }

    std::thread th_;
    mutable std::mutex mu_;
    std::condition_variable cv_, cv_done_;
    std::deque<std::shared_ptr<Item>> q_;
    uint64_t last_id_ = 0, pushed_ = 0, ran_ = 0;
    bool quit_ = false;
};

}  // namespace maya::ds4
