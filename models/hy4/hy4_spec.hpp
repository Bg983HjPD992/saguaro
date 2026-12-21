// models/hy4/hy4_spec.hpp - the Hy4 family's declaration (ref/ARCH-saguaro.md 3; PLAN-p7-hy4-port-1
// unit 1): the ModelSpec's seat for Hy4-Flash (the hy4 engine's one arch, hy_v4_flash), the
// conversation's state parts declared (DRAFT-3: the drafter's included), and the pack's text geometry
// read from <pack>/hy4.txt (tools/hy4/pack_gguf.py's `key value` lines - the same parse the engine's
// Pack does, hy4_pack.hpp's Pack::load).
//
// Pure: no GPU, no engine, no allocation (ARCH 3's "describe() is pure - from the artifact + the host
// facts"). The engine's own Geo lives inside hy4_model.cu; the row's later units' --describe/--plan
// read a pack and fill this in (the pack's sizing - the experts' and the weights' bytes from the
// tensors, the rings' from the engine's layout - is a later unit's; the unsized fields carry 0 until
// then, and describe() says so in the JSON).
//
// The KV arithmetic is the engine's own, re-derived here with its source cited:
//   latent row (F16)     = (kv_lora + rope) * 2            (hy4_pack.hpp:52 Geo::kv_row; hy4_model.cu's
//                                                               kv_rb's F16 branch, kv_row() * 2)
//   latent row (q8)      = ((kv_lora + kv_lora/16 + 2*rope + 15)/16)*16
//                                                           (hy4_kernels.cu:3475 k::kv_q8_row_bytes: the
//                                                               latent int8 in blocks of 32 with F16 scales,
//                                                               the rotated part F16)
//   indexer pool (cell)  = ceil(ix_dim * pool_b / ix_kpool) per indexed layer
//                                                           (pool_b = q8 ? 2 : 4, hy4_model.cu:2196; the
//                                                               pool is one row per completed group of
//                                                               ix_kpool positions, el::pool_rows /
//                                                               el::pool_grown_rows, hy4_elastic.hpp:51-57)
//   indexed layers       = the trunk's layers with swa[il] == 0 (hy4_model.cu:1801's nix count)
//   the whole model's per-position rows = row * (nix * copies + drafter)
//                                                           (hy4_elastic.hpp:147 el::kv_bytes_token - copies
//                                                               the --tp members' copies, a plan fact; the
//                                                               declaration is per device, copies = 1)
#pragma once

#include "saguaro/config/tuning_table_generated.hpp"
#include "saguaro/model/model.hpp"

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

namespace saguaro::model::hy4 {

// ---- the geometry (the facts describe() needs; every field the pack sizes carries 0 until the later unit) ----

struct Geometry {
    // identity (hy4.txt's keys; the engine runs one arch, hy_v4_flash)
    std::string family = "hy4";
    std::string architecture = "hy_v4_flash";
    std::string name;                    // the pack's name (the folder's)
    int64_t trained_context = 0;         // context_length
    int64_t vocab = 0;                   // n_vocab
    int layers = 0;                      // n_layer
    // attention / KV geometry (hy4.txt's keys)
    int kv_lora = 0;                     // kv_lora (the latent cache row's normed part)
    int rope = 0;                        // rope_dim (the latent cache row's rotated part)
    bool kv_q8 = false;                  // the latent rows' layout the plan picked (--kv q8; 0: F16 - the
                                         // declaration's seat until the later unit's plan reads it)
    int ix_dim = 0;                      // ix_dim (the indexer's pooled keys' row width)
    int ix_kpool = 0;                    // ix_kpool (a pool row per completed group of this many positions)
    int n_swa = 0;                       // n_swa (the sliding-window layers)
    std::vector<int> swa;                // swa (per layer: 1 the sliding-window layer's latent rows ring,
                                         // 0 the indexed layer's rows a position)
    int indexed_layers() const {         // (hy4_model.cu:1801's nix count over the trunk's layers)
        int n = 0;
        for (int il = 0; il < layers; ++il) n += il < (int) swa.size() && swa[(size_t) il] ? 0 : 1;
        return n;
    }
    // the routed experts (the pack's tensors size them - the later unit; 0 until then)
    int n_experts = 0;                   // n_expert
    int experts_per_token = 0;           // n_expert_used
    int dense_layers = 0;                // n_dense_lead (the leading dense layers)
    int64_t expert_bytes = 0;            // one routed expert's bytes (the engine's expert_bytes(), per layer)
    std::string expert_quant;            // the pack's expert types (ggml's Q4_K / Q8_0 / BF16 - per tensor)
    int64_t expert_staging_bytes = 0;    // the pinned staging the upload needs per expert (must(h, node)'s share)
    // the dense weights (the pack's tensors size them - the later unit; 0 until then)
    int64_t weights_bytes_per_layer = 0;
    // the conversation's state
    int64_t rings_fixed_bytes = 0;       // the rings' bounded rows (the engine's layout sizes them: n_swa *
                                         // ring * kv_rb + indexed * ring * 2 * ix_dim * pool_b + the head
                                         // states' ring; ring is a plan fact - hy4_model.cu:5228)
    bool has_drafter = false;            // the MTP block (n_mtp > 0; the DFly2 drafter's model.dfly_layers.*
                                         // tensors are in tensors.txt, not hy4.txt - the later unit's pack
                                         // reader confirms them)
    int n_mtp = 0;                       // n_mtp (the MTP block's layers)
    // scratch + vision
    int64_t scratch_bytes_per_slot = 0;  // per (row, token) slot's scratch estimate (the engine's arena's
                                         // carve is a plan fact)
    bool vision = false;                 // the pack carries a vision tower (hy4.txt's vision.* keys)
    int64_t vision_peak_bytes = 0;       // the tower's peak at its max input (D-031; the later unit sizes it)
    int vision_tokens_per_picture = 1;
};

// ---- the KV row arithmetic (the engine's, re-derived with the sources cited above) ---------------------------

// The latent cache's row of one position, one layer: F16 (the normed kv_cmpr then the rotated k_pe) or
// the 8-bit layout (kv_q8_row_bytes, hy4_kernels.cu:3475).
constexpr uint64_t kv_row_bytes(const Geometry& g) {
    if (g.kv_lora <= 0 || g.rope <= 0) return 0;
    if (!g.kv_q8) return (uint64_t) (g.kv_lora + g.rope) * 2;
    return ((uint64_t) g.kv_lora + (uint64_t) g.kv_lora / 16 + 2 * (uint64_t) g.rope + 15) / 16 * 16;
}

// The indexer's pooled keys' bytes of one position of one indexed layer (the group scale: one ix_dim x
// pool_b row per completed ix_kpool positions, rounded up).
constexpr uint64_t pool_row_bytes(const Geometry& g) {
    if (g.ix_dim <= 0 || g.ix_kpool <= 0) return 0;
    const uint64_t b = g.kv_q8 ? 2 : 4;   // (pool_b, hy4_model.cu:2196)
    return ((uint64_t) g.ix_dim * b + (uint64_t) g.ix_kpool - 1) / (uint64_t) g.ix_kpool;
}

// The conversation's K/V bytes per position: the indexed layers' latent rows (the sliding-window
// layers' rows ring - the rings' fixed part, not a row a position).
inline uint64_t kv_bytes_per_cell(const Geometry& g) {
    return (uint64_t) g.indexed_layers() * kv_row_bytes(g);
}

// The conversation's indexer bytes per position: the same count over the pooled keys.
inline uint64_t indexer_bytes_per_cell(const Geometry& g) {
    return (uint64_t) g.indexed_layers() * pool_row_bytes(g);
}

// ---- the answer_reserve (D-001: compiled per family; the table's row is the source, never a setting) -------

inline int64_t answer_reserve_cells(std::string_view family) {
    for (const config::FamilyAnswerReserve& row : config::kAnswerReserve)
        if (family == row.family) return row.cells;
    return 32768;   // the table carries every family today; the fallback keeps describe() total
}

// ---- describe() (ARCH 3: pure - from the geometry, no allocation) ------------------------------------------

inline ModelSpec describe(const Geometry& g) {
    ModelSpec s;
    s.info.family = g.family;
    s.info.architecture = g.architecture;
    s.info.name = g.name;
    s.info.trained_context = g.trained_context;
    s.info.vocab = g.vocab;
    s.info.layers = g.layers;

    // the caps (ARCH 3; Hy4's today): one conversation at a time (its READY carries no multi=,
    // serve/models.py's "no parallel") - no reader runs beside decode; a picture's tower the pack
    // carries; the K/V host tier IS the conversation's rows (the KV streaming's pinned host rows,
    // hy4_model.cu's kv_host_rows - not the experts' tier as on DS4); the parallel shapes the engine
    // runs (the layer split, the tensor parallel's Crew/Summer, the CPU lane); the drafter is the MTP
    // block (DraftKind::mtp) - the pack's DFly2 drafter has no DraftKind in the interface's enum (a
    // REPORT open question: whether it maps to dflash or the enum grows); the Turbo features are
    // today's keys' names until P6 item 8's registry (none declared yet).
    Caps& c = s.caps;
    c.read_beside = false;
    c.keep_read = true;
    c.layer_pause = true;
    c.images = g.vision;
    c.kv_host_tier = true;
    c.parallel = {ParallelMode::layer_split, ParallelMode::tp, ParallelMode::cpu_lane};
    c.drafts = {DraftKind::mtp};
    c.turbo = {};

    // the weights that must stay (the trunk's dense/shared, per layer) and the routed experts (the MoE
    // layers past the leading dense ones).  Unsized (0 bytes: the later unit's pack reader sizes them
    // from the tensors) the group is still declared - the shape is the declaration's - with its bytes 0.
    if (g.layers > 0) {
        WeightGroup w;
        w.name = "dense";
        w.bytes = (uint64_t) std::max<int64_t>(0, g.weights_bytes_per_layer);
        w.quant = "";   // (the pack's per-tensor ggml types - the later unit's reader names them)
        w.layers = LayerRange{0, g.layers};
        s.must.push_back(w);
    }
    if (g.n_experts > 0 && g.layers > g.dense_layers) {
        ExpertGroup e;
        e.layers = LayerRange{g.dense_layers, g.layers};
        e.n = g.n_experts;
        e.bytes_per_expert = (uint64_t) std::max<int64_t>(0, g.expert_bytes);
        e.quant = g.expert_quant;
        e.staging_bytes = (uint64_t) std::max<int64_t>(0, g.expert_staging_bytes);
        s.experts.push_back(e);
    }

    // the conversation's state (DRAFT-3: the drafter's parts declared with it).  The latent rows and
    // the indexer's pooled keys are the indexed layers' per-position cells (the elastic reservations'
    // cells today, the claim's cells from the later unit); the rings are the bounded checkpoint state
    // the engine's layout sizes (a plan fact - ring_slack, the chunk, n_swa); the MTP block's rows ride
    // with the conversation (el::kv_bytes_token's drafter term: the block's own latent row of one
    // position, once - it stands on the head's GPU alone; its head ring is the rings' fixed part).
    {
        StatePart kv;
        kv.name = "kv";
        kv.tiers = Tier::both;   // (the KV streaming: the newest positions in VRAM, every position's in
                                 // pinned host memory - hy4_model.cu's kv_res + kv_host_rows)
        kv.bytes_per_cell = kv_bytes_per_cell(g);
        kv.fixed_bytes = 0;
        kv.layers = LayerRange{0, g.layers};
        s.state.push_back(kv);
    }
    {
        StatePart ix;
        ix.name = "indexer";
        ix.tiers = Tier::vram;   // (the pooled keys live in VRAM and grow with the conversation rather
                                 // than go to the host tier - hy4_model.cu:4463-4467's comment)
        ix.bytes_per_cell = indexer_bytes_per_cell(g);
        ix.fixed_bytes = 0;
        ix.layers = LayerRange{0, g.layers};
        s.state.push_back(ix);
    }
    {
        StatePart rings;
        rings.name = "rings";
        rings.tiers = Tier::vram;   // (the engine allocates the rings' rows on the GPUs - caches()'s
                                    // gp.alloc; the snapshots' pinned host rows are the save's, not the
                                    // conversation's state's)
        rings.bytes_per_cell = 0;
        rings.fixed_bytes = (uint64_t) std::max<int64_t>(0, g.rings_fixed_bytes);
        rings.layers = LayerRange{0, g.layers};
        rings.numa = NumaAffinity{};   // -1: the runtime places it on the node of its device (CTX-3a)
        s.state.push_back(rings);
    }
    if (g.has_drafter) {
        StatePart dr;
        dr.name = "drafter";
        dr.tiers = Tier::vram;   // (the MTP block stands on the head's GPU alone, whatever --tp does -
                                 // hy4_elastic.hpp:140-146's comment)
        dr.bytes_per_cell = kv_row_bytes(g);   // (the block's own latent row of one position -
                                               // el::kv_bytes_token's drafter term)
        dr.fixed_bytes = 0;
        dr.layers = LayerRange{0, g.layers};
        s.state.push_back(dr);
    }

    // the scratch (ARCH 3's ScratchFn: bytes for a StepShape per device; unit 1's estimate is the
    // per-slot figure times the shape's slots - the engine's own scratch sizing stays the engine's
    // until the later units' planner sizing)
    const int64_t per_slot = std::max<int64_t>(0, g.scratch_bytes_per_slot);
    s.scratch = [per_slot](const StepShape& shape) {
        return (uint64_t) std::max(1, shape.rows) * (uint64_t) std::max(1, shape.width) * (uint64_t) per_slot;
    };

    if (g.vision) {
        VisionSpec v;
        v.peak_bytes = (uint64_t) std::max<int64_t>(0, g.vision_peak_bytes);
        v.tokens_per_picture = g.vision_tokens_per_picture;
        s.vision = v;
    }

    s.det = DeterminismClass::E1;   // Hy4 is E1: placement-variant, G2's KL floor measured per class
                                    // (DESIGN-p7-mm3-hy4.md's Hy4 row, SPEC-saguaro.md:151)
    s.answer_reserve = answer_reserve_cells(g.family);
    return s;
}

// ---- the pack's text geometry (<pack>/hy4.txt; tools/hy4/pack_gguf.py's `key value` lines) ------------------

// One hy4.txt's key-value lines (the engine's Pack::load's parse, hy4_pack.hpp:86-90: the first space
// splits, a list is comma-separated, a trailing \r goes).  False + err when the file is not there.
inline bool parse_hy4_txt(const std::string& dir, std::vector<std::pair<std::string, std::string>>& kv,
                          std::string& err) {
    std::ifstream f(dir + "/hy4.txt");
    if (!f) {
        err = dir + "/hy4.txt: not found (run tools/hy4/pack_gguf.py --model <model>)";
        return false;
    }
    std::string line;
    while (std::getline(f, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        const size_t sp = line.find(' ');
        if (sp == std::string::npos) continue;
        kv.emplace_back(line.substr(0, sp), line.substr(sp + 1));
    }
    return true;
}

inline std::vector<int> split_ints(const std::string& s) {
    std::vector<int> out;
    std::stringstream ss(s);
    std::string x;
    while (std::getline(ss, x, ','))
        if (!x.empty()) out.push_back(std::atoi(x.c_str()));
    return out;
}

inline std::string get_str(const std::vector<std::pair<std::string, std::string>>& kv,
                           const std::string& key, const std::string& def = "") {
    for (const auto& [k, v] : kv)
        if (k == key) return v;
    return def;
}

inline int64_t get_num(const std::vector<std::pair<std::string, std::string>>& kv,
                       const std::string& key, int64_t def = 0) {
    const std::string v = get_str(kv, key);
    return v.empty() ? def : std::atoll(v.c_str());
}

// The geometry from <pack>/hy4.txt's keys (the engine's Pack::geo reads the same keys, hy4_pack.hpp:143).
// The pack's sizing (the experts' and the weights' bytes, the rings') is not in hy4.txt - the tensors
// size them - so those fields stay 0 until the later unit's pack reader fills them; describe() declares
// the shape with them.
inline Geometry geometry_from_hy4_txt(const std::string& dir, std::string& err) {
    Geometry g;
    std::vector<std::pair<std::string, std::string>> kv;
    if (!parse_hy4_txt(dir, kv, err)) return g;
    g.name = dir.empty() ? "" : dir.substr(dir.find_last_of('/') + 1);
    g.architecture = get_str(kv, "arch", g.architecture);   // (the engine refuses any other: hy4_pack.hpp:91)
    g.vocab = get_num(kv, "n_vocab");
    g.layers = (int) get_num(kv, "n_layer");
    g.trained_context = get_num(kv, "context_length");
    g.kv_lora = (int) get_num(kv, "kv_lora");
    g.rope = (int) get_num(kv, "rope_dim");
    g.ix_dim = (int) get_num(kv, "ix_dim");
    g.ix_kpool = (int) get_num(kv, "ix_kpool");
    g.n_swa = (int) get_num(kv, "n_swa");
    g.swa = split_ints(get_str(kv, "swa"));
    g.n_experts = (int) get_num(kv, "n_expert");
    g.experts_per_token = (int) get_num(kv, "n_expert_used");
    g.dense_layers = (int) get_num(kv, "n_dense_lead");
    g.n_mtp = (int) get_num(kv, "n_mtp");
    g.has_drafter = g.n_mtp > 0;   // (the MTP block; the DFly2 drafter's tensors are tensors.txt's - the
                                   // later unit's pack reader)
    g.vision = !get_str(kv, "vision.dim").empty();   // (the pack's vision.* keys, tools/hy4/pack_gguf.py's
                                                     // vision_geometry; the mmproj file's tensors confirm -
                                                     // a later unit)
    return g;
}

// ---- the JSON (ARCH 3's `--describe <pack>` prints the ModelSpec as JSON; the later unit's CLI prints this) --

inline std::string json_escape(const std::string& s) {
    std::string o;
    o.reserve(s.size() + 8);
    for (char c : s) {
        if (c == '"' || c == '\\') o += '\\', o += c;
        else if ((unsigned char) c < 0x20) {
            char buf[8];
            std::snprintf(buf, sizeof buf, "\\u%04x", (unsigned char) c);
            o += buf;
        } else o += c;
    }
    return o;
}

inline std::string to_json(const ModelSpec& s) {
    std::ostringstream o;
    o << "{\n";
    o << "  \"family\": \"" << json_escape(s.info.family) << "\",\n";
    o << "  \"architecture\": \"" << json_escape(s.info.architecture) << "\",\n";
    o << "  \"name\": \"" << json_escape(s.info.name) << "\",\n";
    o << "  \"trained_context\": " << s.info.trained_context << ",\n";
    o << "  \"vocab\": " << s.info.vocab << ",\n";
    o << "  \"layers\": " << s.info.layers << ",\n";
    o << "  \"det\": \"" << (s.det == DeterminismClass::E0 ? "E0" : "E1") << "\",\n";
    o << "  \"answer_reserve\": " << s.answer_reserve << ",\n";
    o << "  \"caps\": {\"read_beside\": " << (s.caps.read_beside ? "true" : "false")
      << ", \"keep_read\": " << (s.caps.keep_read ? "true" : "false")
      << ", \"layer_pause\": " << (s.caps.layer_pause ? "true" : "false")
      << ", \"images\": " << (s.caps.images ? "true" : "false")
      << ", \"kv_host_tier\": " << (s.caps.kv_host_tier ? "true" : "false") << "},\n";
    o << "  \"must\": [\n";
    for (size_t i = 0; i < s.must.size(); ++i) {
        const WeightGroup& w = s.must[i];
        o << "    {\"name\": \"" << json_escape(w.name) << "\", \"bytes\": " << w.bytes
          << ", \"quant\": \"" << json_escape(w.quant) << "\", \"layers\": [" << w.layers.begin << ", "
          << w.layers.end << "]}";
        o << (i + 1 < s.must.size() ? "," : "") << "\n";
    }
    o << "  ],\n";
    o << "  \"experts\": [\n";
    for (size_t i = 0; i < s.experts.size(); ++i) {
        const ExpertGroup& e = s.experts[i];
        o << "    {\"layers\": [" << e.layers.begin << ", " << e.layers.end << "], \"n\": " << e.n
          << ", \"bytes_per_expert\": " << e.bytes_per_expert << ", \"quant\": \"" << json_escape(e.quant)
          << "\", \"staging_bytes\": " << e.staging_bytes << "}";
        o << (i + 1 < s.experts.size() ? "," : "") << "\n";
    }
    o << "  ],\n";
    o << "  \"state\": [\n";
    for (size_t i = 0; i < s.state.size(); ++i) {
        const StatePart& p = s.state[i];
        o << "    {\"name\": \"" << json_escape(p.name) << "\", \"tiers\": \""
          << (p.tiers == Tier::vram ? "vram" : p.tiers == Tier::host ? "host" : "both")
          << "\", \"bytes_per_cell\": " << p.bytes_per_cell << ", \"fixed_bytes\": " << p.fixed_bytes
          << ", \"layers\": [" << p.layers.begin << ", " << p.layers.end << "], \"numa_node\": "
          << p.numa.node << "}";
        o << (i + 1 < s.state.size() ? "," : "") << "\n";
    }
    o << "  ]\n";
    if (s.vision)
        o << "  ,\"vision\": {\"peak_bytes\": " << s.vision->peak_bytes << ", \"tokens_per_picture\": "
          << s.vision->tokens_per_picture << "}\n";
    o << "}\n";
    return o.str();
}

}  // namespace saguaro::model::hy4