// src/platform/memory.cpp - see include/maya/platform/memory.hpp.
#include "maya/platform/memory.hpp"

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#else
#include <cerrno>
#include <cstring>
#include <sys/mman.h>
#include <sys/resource.h>
#endif

namespace maya::platform {

#if defined(_WIN32)
LockResult lock_resident(void* p, uint64_t bytes) {
    LockResult r;
    if (p == nullptr || bytes == 0) { r.note = "nothing to lock"; return r; }
    HANDLE self = GetCurrentProcess();
    SIZE_T min_ws = 0, max_ws = 0;
    DWORD flags = 0;
    if (!GetProcessWorkingSetSizeEx(self, &min_ws, &max_ws, &flags)) {
        r.note = "GetProcessWorkingSetSizeEx failed (error " + std::to_string(GetLastError()) + ")";
        return r;
    }
    // Locked pages count against the minimum working set, so it must grow by the region plus headroom for the
    // rest of the process. Soft limits: the maximum is not enforced, only the minimum is raised.
    const SIZE_T margin = (SIZE_T) 512 << 20;
    const SIZE_T new_min = min_ws + (SIZE_T) bytes + margin;
    const SIZE_T new_max = max_ws > new_min + margin ? max_ws : new_min + margin;
    if (!SetProcessWorkingSetSizeEx(self, new_min, new_max,
                                    QUOTA_LIMITS_HARDWS_MIN_DISABLE | QUOTA_LIMITS_HARDWS_MAX_DISABLE)) {
        r.note = "SetProcessWorkingSetSizeEx(" + std::to_string((unsigned long long) (new_min >> 20)) +
                 " MiB) failed (error " + std::to_string(GetLastError()) + ")";
        return r;
    }
    const uint64_t chunk = 1ull << 30;
    uint8_t* base = (uint8_t*) p;
    for (uint64_t off = 0; off < bytes; off += chunk) {
        const uint64_t n = bytes - off < chunk ? bytes - off : chunk;
        if (!VirtualLock(base + off, (SIZE_T) n)) {
            r.note = "VirtualLock stopped at " + std::to_string((unsigned long long) (off >> 20)) + " of " +
                     std::to_string((unsigned long long) (bytes >> 20)) + " MiB (error " +
                     std::to_string(GetLastError()) + ")";
            r.ok = off > 0;
            return r;
        }
        r.locked_bytes = off + n;
    }
    r.ok = true;
    r.note = "locked " + std::to_string((unsigned long long) (bytes >> 20)) + " MiB via working-set minimum + VirtualLock";
    return r;
}

void unlock_resident(void* p, uint64_t bytes) {
    if (p == nullptr || bytes == 0) return;
    const uint64_t chunk = 1ull << 30;
    for (uint64_t off = 0; off < bytes; off += chunk)
        VirtualUnlock((uint8_t*) p + off, (SIZE_T) (bytes - off < chunk ? bytes - off : chunk));
}
#else
namespace {
/// basalt 203be122: the soft locked-memory limit is raised to the hard one the first time a lock stops with
/// ENOMEM/EPERM, as other servers do; only a hard limit below the region needs the user. True when it was raised.
bool raise_memlock_to_hard() {
    struct rlimit rl {};
    if (getrlimit(RLIMIT_MEMLOCK, &rl) != 0) return false;
    if (rl.rlim_cur == RLIM_INFINITY || rl.rlim_cur >= rl.rlim_max) return false;
    rl.rlim_cur = rl.rlim_max;
    return setrlimit(RLIMIT_MEMLOCK, &rl) == 0;
}
/// The limit clause of a stopped lock's note: the soft and hard RLIMIT_MEMLOCK and the exact fix, when the refusal
/// was the locked-memory limit and the soft one is finite; empty for any other errno or an unlimited soft limit.
std::string memlock_fix_note(int err, uint64_t want_bytes) {
    if (err != ENOMEM && err != EPERM) return {};
    struct rlimit rl {};
    if (getrlimit(RLIMIT_MEMLOCK, &rl) != 0 || rl.rlim_cur == RLIM_INFINITY) return {};
    const auto mib = [](rlim_t v) {
        return v == RLIM_INFINITY ? std::string("unlimited")
                                  : std::to_string((unsigned long long) (v >> 20)) + " MiB";
    };
    return "the locked-memory limit is " + mib(rl.rlim_cur) + " (hard " + mib(rl.rlim_max) +
           "); set it to at least " + std::to_string((unsigned long long) (want_bytes >> 20)) +
           " MiB plus the engine's other locks: `ulimit -l unlimited`, systemd LimitMEMLOCK=infinity, or memlock in "
           "/etc/security/limits.conf";
}
/// What a stopped lock says: how much of the region it locked, then the limit and the fix, or the errno.
std::string mlock_stop_note(uint64_t locked, uint64_t want, int err) {
    std::string note = "mlock locked " + std::to_string((unsigned long long) (locked >> 20)) + " of " +
                       std::to_string((unsigned long long) (want >> 20)) + " MiB: ";
    const std::string fix = memlock_fix_note(err, want);
    note += fix.empty() ? std::string(std::strerror(err)) : fix;
    return note;
}
}  // namespace

LockResult lock_resident(void* p, uint64_t bytes) {
    LockResult r;
    if (p == nullptr || bytes == 0) { r.note = "nothing to lock"; return r; }
    // Chunked, so a refusal leaves the exact locked size. The soft locked-memory limit is raised to the hard one the
    // first time it stops a chunk, as other servers do; only a hard limit below the region needs the user.
    const uint64_t chunk = 256ull << 20;
    bool raised = false;
    for (uint64_t off = 0; off < bytes; off += chunk) {
        const uint64_t n = bytes - off < chunk ? bytes - off : chunk;
        int rc = mlock((uint8_t*) p + off, (size_t) n);
        if (rc != 0 && (errno == ENOMEM || errno == EPERM) && !raised) {
            raised = true;
            if (raise_memlock_to_hard()) rc = mlock((uint8_t*) p + off, (size_t) n);
        }
        if (rc != 0) {
            const int err = errno;
            r.ok = off > 0;   // what it did lock stays locked; the rest of the region is merely pageable
            r.note = mlock_stop_note(r.locked_bytes, bytes, err);
            return r;
        }
        r.locked_bytes = off + n;
    }
    r.ok = true;
    r.note = raised ? "mlock, soft limit raised to the hard limit" : "mlock";
    return r;
}

void unlock_resident(void* p, uint64_t bytes) {
    if (p != nullptr && bytes != 0) munlock(p, bytes);
}
#endif

}  // namespace maya::platform
