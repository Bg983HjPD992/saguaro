#include "../src/ds4/ds4_draft_placement.hpp"

#include <cmath>
#include <cstdio>
#include <cstdlib>

static void require(bool ok) {
    if (!ok) { std::fputs("draft placement check failed\n", stderr); std::exit(1); }
}

int main() {
    using maya::ds4::draft_gpu_indices;
    std::vector<int> out;
    std::string err;
    // IDs intentionally differ from both vector indices and TP member numbers.
    const std::vector<int> selected{7, 2, 11};
    require(draft_gpu_indices("11", 3, selected, out, err));
    require(out == std::vector<int>({2, 2, 2}));
    require(draft_gpu_indices("7,11,2", 3, selected, out, err));
    require(out == std::vector<int>({0, 2, 1}));
    require(draft_gpu_indices("2,2,7", 3, selected, out, err));
    require(out == std::vector<int>({1, 1, 0}));
    for (const char* value : {"", "0", "-1", "+2", " 2", "2 ", "2,", ",2", "2,,7", "2,7",
                              "2,7,11,2", "2147483648", "999999999999999999999999", "2x", "2,3,11"}) {
        out = {99};
        require(!draft_gpu_indices(value, 3, selected, out, err));
        require(out.empty() && !err.empty());
    }
    require(!draft_gpu_indices("2", 0, selected, out, err));
    require(!draft_gpu_indices("2", 3, {}, out, err));
    require(draft_gpu_indices("2", 1, selected, out, err));
    require(out == std::vector<int>({1}));

    // draft_vram_keep: the DS4_DRAFT_VRAM cap clamped to the member's room (the clamp place_experts' cap path
    // applies) - min(cap, floor(room / unit)), never negative, degenerate room/unit -> 0
    using maya::ds4::draft_vram_keep;
    const double U = 18.9e6;                       // (a 1214 drafter expert's bytes, the cal report's figure)
    require(draft_vram_keep(32, 32 * U, U) == 32);            // (the room holds the whole cap: the cap)
    require(draft_vram_keep(32, 31 * U + U / 2, U) == 31);    // (room for 31.5: 31, the room's bound)
    require(draft_vram_keep(32, 1000 * U, U) == 32);          // (room past the cap: the cap)
    require(draft_vram_keep(0, 100 * U, U) == 0);             // (cap 0: none asked)
    require(draft_vram_keep(-1, 100 * U, U) == 0);            // (a negative cap: none)
    require(draft_vram_keep(32, 0.0, U) == 0);                // (no room left: none)
    require(draft_vram_keep(32, -5.0, U) == 0);               // (a negative room: none, never negative)
    require(draft_vram_keep(32, 100 * U, 0.0) == 0);          // (a zero unit: nothing fits)
    require(draft_vram_keep(32, 100 * U, std::nan("")) == 0); // (a NaN unit: nothing fits)
    require(draft_vram_keep(32, U - 1.0, U) == 0);            // (a hair short of one expert: none)
    require(draft_vram_keep(128, 1e18, U) == 128);            // (a huge room: the cap, no int overflow)
    std::puts("draft placement ID mapping and invalid-input checks passed");
    std::puts("draft_vram_keep clamp checks passed");
}
