// src/ds4/ds4_limits.hpp - the window's size limits in one place (upstream PR 1648's #1631): kWin is the compile-time
// maximum every buffer and table is sized by (32 rows; 16 before); the runtime caps - verify_max()'s and --parallel's -
// stay at 16 rows and 8 conversations unless SAGUARO_DS4_WIN32 is on, so the raise takes effect only where it is asked
// for.  The buffers are made for kWin either way (a few tens of MB more of pinned host memory and per-GPU scratch,
// the answers the same).
#pragma once

#include "maya/platform/env_switch.hpp"
#include "maya/platform/saguaro_env.hpp"

namespace maya::ds4 {

constexpr int kWin = 32;   // tokens a window takes at most (the EXL3 GEMV's activations per job)
constexpr int kPicks = 8;  // routed experts a token can take at most

/// SAGUARO_DS4_WIN32 (off by default): the runtime caps follow kWin - a verify window and --parallel up to kWin rows
/// and conversations - instead of 16 and 8.
inline bool win32_on() {
    return maya::platform::env_switch_value(maya::platform::saguaro_env("DS4_WIN32"));
}

}  // namespace maya::ds4