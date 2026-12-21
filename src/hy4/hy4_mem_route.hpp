// src/hy4/hy4_mem_route.hpp - the Hy4 engine's allocations route through the Ledger here
// (PLAN-p7-hy4-port-1 unit 1; ref/ARCH-saguaro.md 5.1 + 18, SPEC MEM-1/MEM-2; the pattern is the DS4
// port's src/ds4/ds4_mem_route.hpp, itself QFN's engines/qfn/include/strata/core/mem_route.hpp,
// p2-route-allocs).
//
// MEM-1: the Ledger is the one component that knows every device and pinned-host allocation, each with
// an owner tag. Unlike QFN's route (P2), this route makes no raw call of its own: the engine keeps its
// raw calls - the direct cudaMalloc/cudaHostAlloc/cudaHostRegister sites of hy4_model.cu (and the
// elastic VMM pool's driver calls) stay until the row's later units route them (the allowlist entry
// tools/lint/raw_alloc_allow.txt names src/hy4/ until then) - and the engine's central allocation
// shapes record through here: Gpu::alloc (the device memory) and the KvPinner (the streamed host
// rows' granule registration, hy4_model.cu's kv_pinner). The frees un-record BEFORE the raw call
// (QFN's review F2's shape: between a successful free and its un-record another thread's allocation
// can be handed the same address, and a late un-record would then erase the NEW allocation's record).
//
// Observe-only, as P2 and the DS4 port were: the Ledger counts (the owner rows, the conversation
// rows, the per-slot backed bytes); nothing is admitted on it yet - the engine's own sizing (the plan's
// VRAM budget, the elastic pool's budget, the KV streaming's ceilings) stays the engine's until the
// row's later units (DESIGN-p7-mm3-hy4.md's Hy4-2: the planner sizes, the claims book, the HostArena /
// DeviceArena own the elastic K/V). The backend refuses everything: the raw calls are the engine's,
// and the Ledger never allocates in unit 1.
//
// Pure host C++: no CUDA, no HIP (the CPU unit test - models/hy4/tests/hy4_mem_route_test.cpp - runs
// it against the Ledger directly, and the engine's HIP build compiles it unchanged).
#pragma once

#include "saguaro/mem/backend.hpp"
#include "saguaro/mem/ledger.hpp"
#include "saguaro/mem/types.hpp"

#include <cstddef>
#include <mutex>
#include <unordered_map>
#include <vector>

namespace hy4::mem_route {

using saguaro::mem::Backend;
using saguaro::mem::BackendError;
using saguaro::mem::ConvId;
using saguaro::mem::kNoConv;
using saguaro::mem::kNoDevice;
using saguaro::mem::kNoNode;
using saguaro::mem::Ledger;
using saguaro::mem::Owner;
using saguaro::mem::Table;
using saguaro::mem::Tag;
using saguaro::mem::Where;

// The rejecting backend: the engine makes the raw calls itself, so the Ledger's backend is never asked
// to allocate in unit 1 (QFN's ObserverBackend, the DS4 route's, same shape).
class ObserverBackend final : public Backend {
public:
    BackendError alloc_device(int dev, size_t bytes, void** ptr) override {
        (void) dev; (void) bytes; (void) ptr;
        return BackendError::unsupported;
    }
    BackendError free_device(void* ptr) override { (void) ptr; return BackendError::unsupported; }
    BackendError alloc_host(size_t bytes, bool pinned, void** ptr) override {
        (void) bytes; (void) pinned; (void) ptr;
        return BackendError::unsupported;
    }
    BackendError free_host(void* ptr) override { (void) ptr; return BackendError::unsupported; }
    BackendError register_host(void* ptr, size_t bytes) override {
        (void) ptr; (void) bytes;
        return BackendError::unsupported;
    }
    BackendError unregister_host(void* ptr) override { (void) ptr; return BackendError::unsupported; }
    BackendError mem_get_info(int dev, size_t* free_bytes, size_t* total_bytes) override {
        (void) dev; (void) free_bytes; (void) total_bytes;
        return BackendError::unsupported;
    }
    const char* name() const override { return "observer"; }
};

inline Backend& observer_backend() {
    static Backend* b = new ObserverBackend;   // leaked on purpose: the process ends with it
    return *b;
}

// The one Ledger of the process (ARCH 5.1: the one shared structure). Leaked, never destroyed: a routed
// free can run at process exit, and a destroyed Ledger would make that undefined (the DS4 route's note).
inline Ledger& ledger() {
    static Ledger* l = new Ledger(observer_backend());
    return *l;
}

// The whole ledger at one instant (MEM-2; the load table and /metrics read it from here).
inline Table table() { return ledger().table(); }

// ---- the ambient owner scope --------------------------------------------------------------------------

// Who holds the bytes right now, on this thread (QFN's Scope, the DS4 route's, same shape). The engine
// opens a Scope around the allocation phases it knows the owner of (unit 1: the load's expert placement
// -> experts, the elastic K/V's fill and grow -> kv); a routed allocation outside any Scope is recorded
// as Owner::other. The stack is thread-local: a conversation's own thread tags its own bytes.
class Scope {
public:
    Scope(Owner owner, int dev = kNoDevice, ConvId conv = kNoConv) : tag_{owner, conv, dev} {
        stack().push_back(this);
    }
    ~Scope() { stack().pop_back(); }
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;

    Owner owner() const { return tag_.owner; }
    ConvId conv() const { return tag_.conv; }
    int dev() const { return tag_.dev; }

    // The innermost open Scope, or nullptr.
    static const Scope* current() {
        const std::vector<const Scope*>& s = stack();
        return s.empty() ? nullptr : s.back();
    }

private:
    Tag tag_;
    static std::vector<const Scope*>& stack() {
        static thread_local std::vector<const Scope*> s;
        return s;
    }
};

// The tag a routed allocation gets: the innermost Scope's owner / conversation / device. Unlike QFN's
// route there is no device probe here (no CUDA in this header): the caller passes the device it
// allocated on (Gpu::alloc's dev; the pinned kinds take the node), so the tag's device is the Scope's
// or kNoDevice.
inline Tag ambient_tag() {
    Tag tag;
    const Scope* s = Scope::current();
    if (s != nullptr) {
        tag.owner = s->owner();
        tag.conv = s->conv();
        tag.dev = s->dev();
    }
    return tag;
}

// ---- the tracked pointers (the frees' half of the pair) ------------------------------------------------

struct Record {
    Where where = Where::device;
    int dev = kNoDevice;
    int node = kNoNode;
    size_t bytes = 0;
    Tag tag;
};

inline std::mutex& tracked_mu() {
    static std::mutex m;
    return m;
}

inline std::unordered_map<void*, Record>& tracked() {
    static std::unordered_map<void*, Record> t;
    return t;
}

// Record an allocation the caller already made: the pointer goes into the route's map (so its free
// finds it) and the bytes into the Ledger (so the owner row, the conversation row and the view's backed
// bytes grow). The map entry is keyed by the pointer alone, so this assignment would silently overwrite
// a live record if one were still there - the routed frees never leave one (they untrack before the raw
// call), so the overwrite only ever replaces a record the route itself is about to fail to remove.
inline void track_alloc(void* p, Where where, int dev, int node, size_t bytes, const Tag& tag) {
    if (p == nullptr || bytes == 0) return;
    {
        std::lock_guard lock(tracked_mu());
        tracked()[p] = Record{where, dev, node, bytes, tag};
    }
    (void) ledger().note_alloc(where, dev, node, bytes, tag);
}

// The un-record half of the pair: erase the pointer's record and charge the Ledger's un-record with the
// removed record's own where/dev/node/bytes/tag. Returns false when the route never saw the pointer (a
// raw allocation the route does not cover yet - one of the engine's direct sites, or another
// library's): a pure pass-through, nothing to un-record. Callers run this BEFORE the raw free (F2).
inline bool untrack(void* p) {
    if (p == nullptr) return false;
    Record out;
    bool found = false;
    {
        std::lock_guard lock(tracked_mu());
        auto it = tracked().find(p);
        if (it != tracked().end()) {
            out = it->second;
            tracked().erase(it);
            found = true;
        }
    }
    if (found) ledger().note_free(out.where, out.dev, out.node, out.bytes, out.tag);
    return found;
}

// The tracked pointers' count (the tests' pairing check).
inline size_t tracked_count() {
    std::lock_guard lock(tracked_mu());
    return tracked().size();
}

}  // namespace hy4::mem_route