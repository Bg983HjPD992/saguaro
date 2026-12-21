// models/hy4/tests/hy4_spec_test.cpp - the Hy4 family's declaration (PLAN-p7-hy4-port-1 unit 1):
// the KV arithmetic (the engine's kv_rb / kv_q8_row_bytes / pool rows re-derived), describe()'s
// ModelSpec (the state parts, the caps, the compiled answer_reserve, the scratch), the pack's hy4.txt
// parser (a fixture file) and the family registry. CPU only: no GPU, no engine, no pack.
#include "hy4/hy4_spec.hpp"

#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>

using namespace saguaro::model;

static int g_failures = 0;

#define CHECK(cond)                                                              \
    do {                                                                         \
        if (!(cond)) {                                                           \
            std::fprintf(stderr, "%s:%d: FAIL: %s\n", __FILE__, __LINE__, #cond); \
            ++g_failures;                                                        \
        }                                                                        \
    } while (0)

// ---- the KV row arithmetic (the engine's kv_rb / k::kv_q8_row_bytes / the pool's rows) --------------------

static void test_rows() {
    hy4::Geometry g;
    g.kv_lora = 512;
    g.rope = 64;
    // F16: the normed kv_cmpr (kv_lora) then the rotated k_pe (rope), 2 bytes a value
    // (hy4_pack.hpp:52's kv_row() = kv_lora + rope; hy4_model.cu's kv_rb's F16 branch)
    CHECK(hy4::kv_row_bytes(g) == 1152);
    // q8: the latent int8 in blocks of 32 with F16 scales, the rotated part F16
    // (hy4_kernels.cu:3475 k::kv_q8_row_bytes: ((512 + 512/16 + 2*64 + 15)/16)*16 = 672)
    g.kv_q8 = true;
    CHECK(hy4::kv_row_bytes(g) == 672);
    // the engine's own arithmetic, recomputed here the way kv_q8_row_bytes writes it
    auto engine_q8 = [](int kv_lora, int n_rot) {
        return (size_t) (kv_lora + kv_lora / 16 + 2 * n_rot + 15) / 16 * 16;
    };
    for (int kl : {32, 64, 128, 256, 512, 1024})
        for (int nr : {2, 16, 64, 128}) {
            g.kv_lora = kl;
            g.rope = nr;
            g.kv_q8 = true;
            CHECK(hy4::kv_row_bytes(g) == engine_q8(kl, nr));
            g.kv_q8 = false;
            CHECK(hy4::kv_row_bytes(g) == (size_t) (kl + nr) * 2);
        }
    // the indexer's pooled keys: one ix_dim x pool_b row per completed ix_kpool positions
    // (pool_b = q8 ? 2 : 4, hy4_model.cu:2196; el::pool_rows / pool_grown_rows, hy4_elastic.hpp:51-57)
    g.kv_lora = 512;
    g.rope = 64;
    g.ix_dim = 128;
    g.ix_kpool = 4;
    g.kv_q8 = false;
    CHECK(hy4::pool_row_bytes(g) == 128);   // ceil(128 * 4 / 4)
    g.kv_q8 = true;
    CHECK(hy4::pool_row_bytes(g) == 64);    // ceil(128 * 2 / 4)
    g.ix_kpool = 3;
    CHECK(hy4::pool_row_bytes(g) == 86);    // ceil(256 / 3) = 86
    // the per-position bytes over the indexed layers (the sliding-window layers' rows ring)
    g.kv_q8 = false;
    g.ix_kpool = 4;
    g.layers = 4;
    g.swa = {0, 1, 0, 1};
    CHECK(g.indexed_layers() == 2);
    CHECK(hy4::kv_bytes_per_cell(g) == 2u * 1152u);
    CHECK(hy4::indexer_bytes_per_cell(g) == 2u * 128u);
    // an empty geometry's rows are 0 (describe() stays total)
    CHECK(hy4::kv_row_bytes(hy4::Geometry{}) == 0);
    CHECK(hy4::pool_row_bytes(hy4::Geometry{}) == 0);
}

// ---- a fully sized geometry (a Hy4-Flash shape: 42 layers, 512 + 64's latent rows) -------------------------

static hy4::Geometry sized_geometry() {
    hy4::Geometry g;
    g.name = "Hy4-Flash";
    g.trained_context = 131072;
    g.vocab = 120000;
    g.layers = 42;
    g.kv_lora = 512;
    g.rope = 64;
    g.ix_dim = 128;
    g.ix_kpool = 4;
    g.n_swa = 21;
    g.swa.assign(42, 0);
    for (int il = 1; il < 42; il += 2) g.swa[(size_t) il] = 1;   // every other layer slides
    g.n_experts = 128;
    g.experts_per_token = 8;
    g.dense_layers = 1;
    g.expert_bytes = 4300000;
    g.expert_quant = "Q4_K";
    g.expert_staging_bytes = 1024;
    g.weights_bytes_per_layer = 20000000;
    g.rings_fixed_bytes = 1234567;
    g.n_mtp = 1;
    g.has_drafter = true;
    g.scratch_bytes_per_slot = 8192;
    g.vision = true;
    g.vision_peak_bytes = 500000000;
    return g;
}

static void test_describe() {
    const hy4::Geometry g = sized_geometry();
    const ModelSpec s = hy4::describe(g);

    CHECK(s.info.family == "hy4");
    CHECK(s.info.architecture == "hy_v4_flash");
    CHECK(s.info.name == "Hy4-Flash");
    CHECK(s.info.trained_context == 131072);
    CHECK(s.info.vocab == 120000);
    CHECK(s.info.layers == 42);

    // the caps (ARCH 3; Hy4's today): solo (no reader beside decode), the pictures the pack carries,
    // the K/V host tier IS the conversation's rows (the KV streaming), the three parallel shapes,
    // the MTP block's drafts
    CHECK(!s.caps.read_beside);
    CHECK(s.caps.keep_read);
    CHECK(s.caps.layer_pause);
    CHECK(s.caps.images);            // the fixture has a vision tower
    CHECK(s.caps.kv_host_tier);      // the KV streaming's pinned host rows are the conversations'
    CHECK(s.caps.parallel.size() == 3);
    CHECK(s.caps.drafts.size() == 1 && s.caps.drafts[0] == DraftKind::mtp);
    CHECK(s.caps.turbo.empty());

    // the must / experts groups
    CHECK(s.must.size() == 1);
    CHECK(s.must[0].name == "dense");
    CHECK(s.must[0].bytes == 20000000u);
    CHECK(s.must[0].layers.begin == 0 && s.must[0].layers.end == 42);
    CHECK(s.experts.size() == 1);
    CHECK(s.experts[0].n == 128);
    CHECK(s.experts[0].bytes_per_expert == 4300000u);
    CHECK(s.experts[0].layers.begin == 1 && s.experts[0].layers.end == 42);
    CHECK(s.experts[0].staging_bytes == 1024u);

    // the state parts (DRAFT-3: the drafter's declared with the conversation's)
    CHECK(s.state.size() == 4);
    CHECK(s.state[0].name == "kv");
    CHECK(s.state[0].tiers == Tier::both);   // (the KV streaming: VRAM's ring + the host's every row)
    // 21 indexed layers (42 - the 21 sliding) x 1152 bytes a row
    CHECK(s.state[0].bytes_per_cell == 21u * 1152u);
    CHECK(s.state[1].name == "indexer");
    CHECK(s.state[1].tiers == Tier::vram);
    CHECK(s.state[1].bytes_per_cell == 21u * 128u);
    CHECK(s.state[2].name == "rings");
    CHECK(s.state[2].tiers == Tier::vram);   // (the engine allocates the rings' rows on the GPUs)
    CHECK(s.state[2].fixed_bytes == 1234567u);
    CHECK(s.state[2].numa.node == -1);   // CTX-3a: the runtime places it on the device's node
    CHECK(s.state[3].name == "drafter");
    CHECK(s.state[3].tiers == Tier::vram);   // (the MTP block stands on the head's GPU alone)
    CHECK(s.state[3].bytes_per_cell == 1152u);   // (the block's own latent row - el::kv_bytes_token's term)
    CHECK(s.state[3].fixed_bytes == 0);

    // the scratch (the per-slot figure times the shape's slots)
    CHECK(s.scratch != nullptr);
    CHECK(s.scratch(StepShape{2, 3}) == 2u * 3u * 8192u);
    CHECK(s.scratch(StepShape{1, 1}) == 8192u);

    // the vision + the determinism class + the compiled answer_reserve (D-001; the table's row)
    CHECK(s.vision.has_value());
    CHECK(s.vision->peak_bytes == 500000000u);
    CHECK(s.det == DeterminismClass::E1);
    int64_t table_cells = 0;
    bool found = false;
    for (const saguaro::config::FamilyAnswerReserve& row : saguaro::config::kAnswerReserve) {
        if (std::string(row.family) == "hy4") {
            table_cells = row.cells;
            found = true;
        }
    }
    CHECK(found);
    CHECK(s.answer_reserve == 32768);
    CHECK(s.answer_reserve == table_cells);   // the table's row is the source, never a retyped constant
}

static void test_describe_unsized_and_q8() {
    // an empty geometry: the shape is declared with zeros, no group without a layer range
    const ModelSpec empty = hy4::describe(hy4::Geometry{});
    CHECK(empty.state.size() == 3);   // kv, indexer, rings (no drafter: n_mtp 0)
    CHECK(empty.state[0].bytes_per_cell == 0);
    CHECK(empty.must.empty());
    CHECK(empty.experts.empty());
    CHECK(!empty.vision.has_value());
    CHECK(empty.answer_reserve == 32768);

    // the q8 layout: the rows' bytes are kv_q8_row_bytes', the pool's half (pool_b 2 not 4)
    hy4::Geometry g = sized_geometry();
    g.kv_q8 = true;
    const ModelSpec s = hy4::describe(g);
    CHECK(s.state[0].bytes_per_cell == 21u * 672u);
    CHECK(s.state[1].bytes_per_cell == 21u * 64u);
    CHECK(s.state[3].bytes_per_cell == 672u);

    // no drafter: the state is three parts (the MTP block absent)
    g = sized_geometry();
    g.has_drafter = false;
    g.n_mtp = 0;
    CHECK(hy4::describe(g).state.size() == 3);
}

// ---- the pack's hy4.txt parser (a fixture file; the engine's Pack::load reads the same keys) ---------------

static void test_hy4_txt_parser() {
    // a unique folder per run (the counter keeps two runs of the suite from colliding; no getpid: the
    // tree builds on Windows too)
    static int run = 0;
    const std::filesystem::path dir =
        std::filesystem::temp_directory_path() / ("hy4_spec_test-" + std::to_string(++run));
    std::filesystem::create_directories(dir);
    {
        std::ofstream f(dir / "hy4.txt");
        f << "arch hy_v4_flash\n";
        f << "n_layer 42\n";
        f << "n_mtp 1\n";
        f << "n_embd 3072\n";
        f << "n_vocab 120000\n";
        f << "context_length 131072\n";
        f << "n_expert 128\n";
        f << "n_expert_used 8\n";
        f << "n_dense_lead 1\n";
        f << "kv_lora 512\n";
        f << "rope_dim 64\n";
        f << "ix_dim 128\n";
        f << "ix_kpool 4\n";
        f << "n_swa 21\n";
        f << "swa 0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1,0,1\r\n";
        // (21 sliding layers among the 42: the list alternates 0,1 twenty-one times)
        f << "vision.dim 1152\n";
        f << "model_dir /somewhere\n";
    }
    std::string err;
    const hy4::Geometry g = hy4::geometry_from_hy4_txt(dir.string(), err);
    CHECK(err.empty());
    CHECK(g.vocab == 120000);
    CHECK(g.layers == 42);
    CHECK(g.trained_context == 131072);
    CHECK(g.kv_lora == 512);
    CHECK(g.rope == 64);
    CHECK(g.ix_dim == 128);
    CHECK(g.ix_kpool == 4);
    CHECK(g.n_swa == 21);
    CHECK(g.n_experts == 128);
    CHECK(g.experts_per_token == 8);
    CHECK(g.dense_layers == 1);
    CHECK(g.n_mtp == 1);
    CHECK(g.has_drafter);
    CHECK(g.vision);
    CHECK(g.architecture == "hy_v4_flash");
    CHECK(g.swa.size() == 42);   // (the trailing \r of the last list line went with the parse)
    CHECK(g.indexed_layers() == 21);
    // the pack's sizing is not in hy4.txt: the later unit's pack reader fills them (the fields stay 0)
    CHECK(g.expert_bytes == 0);
    CHECK(g.weights_bytes_per_layer == 0);
    CHECK(g.rings_fixed_bytes == 0);

    // a pack without hy4.txt: the error names the file (the engine's Pack::load's words)
    err.clear();
    const hy4::Geometry m = hy4::geometry_from_hy4_txt((dir / "nope").string(), err);
    CHECK(!err.empty());
    CHECK(err.find("hy4.txt") != std::string::npos);
    CHECK(m.layers == 0);

    std::filesystem::remove_all(dir);
}

// ---- the JSON (ARCH 3's --describe prints the ModelSpec as JSON) -------------------------------------------

static void test_json() {
    const ModelSpec s = hy4::describe(sized_geometry());
    const std::string j = hy4::to_json(s);
    CHECK(j.find("\"family\": \"hy4\"") != std::string::npos);
    CHECK(j.find("\"det\": \"E1\"") != std::string::npos);
    CHECK(j.find("\"answer_reserve\": 32768") != std::string::npos);
    CHECK(j.find("\"name\": \"kv\"") != std::string::npos);
    CHECK(j.find("\"bytes_per_cell\": 24192") != std::string::npos);   // 21 * 1152
    CHECK(j.find("\"name\": \"drafter\"") != std::string::npos);
    CHECK(j.find("\"vision\"") != std::string::npos);
}

// ---- the family registry (ARCH 3's register_family; the fake stands in for a family) ------------------------

namespace {

struct FakeModel final : public Model {
    Status bind(const BindInput&) override { return {}; }
    Status prefill(const SeqView&, std::span<const int32_t>, ReadCtx&) override { return {}; }
    Status decode(const Step&, StepOut&) override { return {}; }
};

ModelSpec fake_describe(const ModelConfig&) {
    ModelSpec s;
    s.info.family = "fake-test";
    return s;
}

std::unique_ptr<Model> fake_factory(const ModelConfig&) { return std::make_unique<FakeModel>(); }

}  // namespace

static void test_registry() {
    CHECK(find_family("fake-test") == nullptr);
    CHECK(find_family("hy4") == nullptr);   // unit 1's test binary does not link register.cpp
    register_family("fake-test", &fake_describe, &fake_factory);
    const Family* f = find_family("fake-test");
    CHECK(f != nullptr);
    CHECK(f && f->family == "fake-test");
    CHECK(f && f->describe != nullptr && f->factory != nullptr);
    if (f != nullptr && f->describe != nullptr && f->factory != nullptr) {
        const ModelSpec s = f->describe(ModelConfig{});
        CHECK(s.info.family == "fake-test");
        std::unique_ptr<Model> m = f->factory(ModelConfig{});
        CHECK(m != nullptr);
    }
    bool listed = false;
    for (const std::string& n : family_names()) listed |= (n == "fake-test");
    CHECK(listed);
    // a re-registration replaces the family's entry (the tests' fakes' shape)
    register_family("fake-test", &fake_describe, &fake_factory);
    CHECK(find_family("fake-test") != nullptr);
}

int main() {
    test_rows();
    test_describe();
    test_describe_unsized_and_q8();
    test_hy4_txt_parser();
    test_json();
    test_registry();
    if (g_failures != 0) {
        std::fprintf(stderr, "hy4_spec_test: %d failure(s)\n", g_failures);
        return 1;
    }
    std::printf("hy4_spec_test: ok\n");
    return 0;
}