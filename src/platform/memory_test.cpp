// src/platform/memory_test.cpp - plan v0.3 P0.1: lock_resident on a 256 MiB region (CPU only, no GPU, no model).
#include "maya/platform/memory.hpp"

#include <cstdio>
#include <cstdlib>
#include <cstring>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <psapi.h>
#pragma comment(lib, "psapi.lib")
#else
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

#if !defined(_WIN32)
// A child process with the given locked-memory limits locks 64 MiB: a soft limit below a hard one that holds the
// region is raised and the lock completes; a hard limit below the region stops it with the limit and the fix named.
int memlock_limit_cases() {
    int fail = 0;
    struct Case { const char* name; uint64_t soft, hard; bool want_ok; };
    const uint64_t MiB = 1ull << 20;
    const Case cases[] = {{"soft 8 MiB, hard unlimited", 8 * MiB, ~0ull, true},
                          {"soft and hard 8 MiB", 8 * MiB, 8 * MiB, false}};
    for (const Case& c : cases) {
        const pid_t pid = fork();
        if (pid == 0) {
            struct rlimit rl {};
            rl.rlim_cur = c.soft == ~0ull ? RLIM_INFINITY : (rlim_t) c.soft;
            rl.rlim_max = c.hard == ~0ull ? RLIM_INFINITY : (rlim_t) c.hard;
            if (setrlimit(RLIMIT_MEMLOCK, &rl) != 0) _exit(3);   // the parent's own hard limit is below the case
            const uint64_t bytes = 64 * MiB;
            void* p = std::malloc(bytes);
            std::memset(p, 1, bytes);
            const maya::platform::LockResult r = maya::platform::lock_resident(p, bytes);
            std::printf("memlock %-28s -> ok=%d locked=%llu MiB (%s)\n", c.name, (int) r.ok,
                        (unsigned long long) (r.locked_bytes >> 20), r.note.c_str());
            std::fflush(stdout);
            const bool good = c.want_ok ? (r.ok && r.locked_bytes == bytes)
                                        : (r.locked_bytes < bytes && r.note.find("ulimit -l") != std::string::npos &&
                                           r.note.find("LimitMEMLOCK") != std::string::npos);
            _exit(good ? 0 : 1);
        }
        int st = 0;
        waitpid(pid, &st, 0);
        const int code = WIFEXITED(st) ? WEXITSTATUS(st) : 1;
        if (code == 3) { std::printf("memlock %-28s -> SKIPPED (this process's hard limit is lower)\n", c.name); continue; }
        if (code != 0) { std::printf("memlock %-28s -> WRONG\n", c.name); fail = 1; }
    }
    return fail;
}
#endif

int main() {
    int memlock_fail = 0;
#if !defined(_WIN32)
    memlock_fail = memlock_limit_cases();
#endif
    const uint64_t bytes = 256ull << 20;
#if defined(__linux__)
    // the test locks the whole region, so it needs the lock limit to cover it: a container's default is 8 MB
    struct rlimit rl{};
    if (getrlimit(RLIMIT_MEMLOCK, &rl) == 0 && rl.rlim_cur != RLIM_INFINITY && rl.rlim_cur < bytes) {
        std::printf("platform_memory_test: skipped (RLIMIT_MEMLOCK is %llu MiB, under the %llu MiB the test locks)\n",
                    (unsigned long long) (rl.rlim_cur >> 20), (unsigned long long) (bytes >> 20));
        return memlock_fail;
    }
#endif
    void* p = std::malloc(bytes);
    if (p == nullptr) return 2;
    std::memset(p, 1, bytes);
    const maya::platform::LockResult r = maya::platform::lock_resident(p, bytes);
    std::printf("lock_resident: ok=%d locked=%llu MiB (%s)\n", (int) r.ok, (unsigned long long) (r.locked_bytes >> 20),
                r.note.c_str());
    int fail = !(r.ok && r.locked_bytes == bytes);
    fail |= memlock_fail;
#if defined(_WIN32)
    PROCESS_MEMORY_COUNTERS pmc{};
    GetProcessMemoryInfo(GetCurrentProcess(), &pmc, sizeof pmc);
    std::printf("working set %llu MiB\n", (unsigned long long) (pmc.WorkingSetSize >> 20));
    fail |= pmc.WorkingSetSize < bytes;
#endif
    maya::platform::unlock_resident(p, bytes);
    std::free(p);
    std::printf("platform_memory_test: %s\n", fail ? "FAILED" : "OK");
    return fail;
}
