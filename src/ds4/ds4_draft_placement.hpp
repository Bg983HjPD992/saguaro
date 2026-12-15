#pragma once

#include <algorithm>
#include <cmath>
#include <climits>
#include <string>
#include <string_view>
#include <vector>

namespace maya::ds4 {

// Device IDs are those printed at startup, not positions in a TP group's member list.
// Return indices into the selected-device vector, so a filtered/noncontiguous selection works too.
inline bool draft_gpu_indices(std::string_view value, int blocks, const std::vector<int>& device_ids,
                              std::vector<int>& indices, std::string& err) {
    indices.clear();
    err.clear();
    auto fail = [&]() {
        indices.clear();
        err = "DS4_DRAFT_GPU requires one selected GPU ID, or one per DSpark block (" +
              std::to_string(blocks) + ")";
        return false;
    };
    if (blocks <= 0 || value.empty()) return fail();
    size_t pos = 0;
    while (pos < value.size()) {
        int id = 0;
        const size_t begin = pos;
        while (pos < value.size() && value[pos] >= '0' && value[pos] <= '9') {
            const int digit = value[pos++] - '0';
            if (id > (INT_MAX - digit) / 10) return fail();
            id = id * 10 + digit;
        }
        if (pos == begin) return fail();
        auto it = std::find(device_ids.begin(), device_ids.end(), id);
        if (it == device_ids.end()) return fail();
        indices.push_back((int) (it - device_ids.begin()));
        if (indices.size() > (size_t) blocks) return fail();
        if (pos == value.size()) break;
        if (value[pos++] != ',' || pos == value.size()) return fail();
    }
    if (indices.size() == 1) indices.resize((size_t) blocks, indices[0]);
    if (indices.size() != (size_t) blocks) return fail();
    return true;
}

// How many VRAM experts a DSpark block's DS4_DRAFT_VRAM cap keeps: the cap, but never more than the block's member's
// room left holds (room / the expert's bytes) - the clamp place_experts' cap path always applied (the floor of the
// room over the unit), now named and tested here.  When the room - not the cap - is the smaller, the load's per-block
// line (DS4_DRAFT_VRAM's "at most N" vs the slots kept) says so: a cap the room could not fill is visible at the
// load instead of silently bounded (the 12-15 4x T4 read: cap 32 asked, the room's own number was nowhere read).
inline int draft_vram_keep(int cap, double room, double unit) {
    if (cap <= 0) return 0;
    if (!(unit > 0.0) || !(room > 0.0)) return 0;   // (a zero/NaN unit or no room: nothing fits)
    const double fit = std::floor(room / unit);
    if (fit >= (double) cap) return cap;
    return fit > 0.0 ? (int) fit : 0;
}

}  // namespace maya::ds4
