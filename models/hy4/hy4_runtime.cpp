// models/hy4/hy4_runtime.cpp - the Hy4 family's Model over today's engine (PLAN-p7-hy4-port-1
// unit 1). The engine's forward() runs unchanged - today's Hy4 decode/prefill kernels; the engine's
// own memory is recorded through the Ledger route (src/hy4/hy4_mem_route.hpp) as it loads.
#include "hy4_runtime.hpp"

#include "hy4/hy4_spec.hpp"
#include "hy4_model.hpp"

#include <utility>
#include <vector>

namespace eng = ::hy4;   // (the engine's namespace; this file's own is saguaro::model::hy4)

namespace saguaro::model::hy4 {

namespace {

// The runtime's logits window, usable by the engine's host-side logits_out (head_tail's
// cudaMemcpyDeviceToHost, hy4_model.cu:11371): set with rows, one row and one cell at least, the
// model's vocab, and host-accessible (a device window waits for the sampler's device backend, P8).
// The window's rows pointer is the runtime's buffer: const in the sampler's type, written by the
// model (ARCH 3.1; model.hpp's StepOut note) - the cast is the interface's own seat.
float* logits_target(const sample::LogitsWindow& w, int vocab, std::string& why) {
    if (w.rows == nullptr) return nullptr;
    if (w.n_rows < 1 || w.width < 1) { why = "the logits window holds no row"; return nullptr; }
    if (w.vocab != vocab) { why = "the logits window's vocab is " + std::to_string(w.vocab) + ", the model's " +
                                 std::to_string(vocab);
                            return nullptr; }
    if (w.where == sample::Where::kDevice) { why = "the logits window is on the device"; return nullptr; }
    return const_cast<float*>(w.rows);
}

}  // namespace

struct Hy4Model::Impl {
    explicit Impl(const saguaro::model::ModelConfig& cfg) : cfg(cfg) {
        std::string err;
        geometry = geometry_from_hy4_txt(cfg.pack, err);
        geometry_err = std::move(err);
        spec = describe(geometry);
        engine = std::make_unique<eng::Model>();
    }

    saguaro::model::ModelConfig cfg;
    Geometry geometry;
    std::string geometry_err;   // the pack's hy4.txt could not be read (bind() fails on it as the engine does)
    saguaro::model::ModelSpec spec;
    std::unique_ptr<eng::Model> engine;
    const saguaro::mem::PlanResult* plan = nullptr;   // kept for the later units (nothing reads them yet)
    const saguaro::exec::Plan* exec = nullptr;
};

Hy4Model::Hy4Model(const saguaro::model::ModelConfig& cfg) : p_(std::make_unique<Impl>(cfg)) {}

Hy4Model::~Hy4Model() = default;

saguaro::model::Status Hy4Model::bind(const saguaro::model::Model::BindInput& in) {
    if (!p_->geometry_err.empty()) return saguaro::model::Status::fail(p_->geometry_err);
    eng::Options o;
    o.pack = p_->cfg.pack;
    if (p_->cfg.max_context > 0)
        o.max_ctx = p_->cfg.max_context;
    else if (p_->geometry.trained_context > 0)
        o.max_ctx = p_->geometry.trained_context;   // (ModelConfig's "0: the family's trained context";
                                                     // 0: the engine's own default, 32768)
    o.gpus = p_->cfg.devices;
    o.tp = p_->cfg.tp;
    o.vision = p_->cfg.vision;
    // (the one bool maps to the MTP block - the pack's DFly2 drafter's choice is --drafting's, the
    // engine's own (hy4_main.cpp:41-55); the runtime's drafter seat is a later unit's)
    o.mtp = p_->cfg.drafter;
    // (cfg.parallel (G) has no engine seat: Hy4 runs one conversation at a time - its READY carries no
    //  multi=, serve/models.py's "no parallel". cfg.lookup has none either: lookup/suffix drafting is
    //  runtime-provided, never the family's - model.hpp's DraftKind note.)
    std::string err;
    if (!p_->engine->load(o, err)) return saguaro::model::Status::fail(err);
    p_->plan = in.plan;
    p_->exec = in.exec;
    return {};
}

saguaro::model::Status Hy4Model::prefill(const saguaro::model::SeqView& row, std::span<const int32_t> chunk,
                                         saguaro::model::ReadCtx& ctx) {
    if (p_->engine == nullptr) return saguaro::model::Status::fail("hy4: not bound");
    if (chunk.empty()) return saguaro::model::Status::fail("hy4: an empty prefill chunk");
    // (the engine is solo: it keeps one sequence of its own - SeqView.conv names the runtime's
    // admission's conversation, the mapping from unit 2; row.pos is the engine's pos0, which forward()
    // checks against the rings - resumable(pos0). ctx.handles / ctx.scratch stay the engine's: the
    // runtime's handles arrive with P4's sched, the scratch sizing with the later units' planner.)
    std::string why;
    float* logits_out = ctx.logits != nullptr ? logits_target(*ctx.logits, p_->engine->vocab(), why) : nullptr;
    if (ctx.logits != nullptr && logits_out == nullptr && ctx.logits->rows != nullptr)
        return saguaro::model::Status::fail("hy4: prefill: " + why);
    std::string err;
    if (!p_->engine->forward(chunk.data(), (int) chunk.size(), row.pos, logits_out != nullptr ? 1 : 0,
                             logits_out, err))
        return saguaro::model::Status::fail(err);
    return {};
}

saguaro::model::Status Hy4Model::decode(const saguaro::model::Step& step, saguaro::model::StepOut& out) {
    if (p_->engine == nullptr) return saguaro::model::Status::fail("hy4: not bound");
    if (step.shape.width != 1)
        return saguaro::model::Status::fail(
            "hy4: a verify window (width > 1) arrives with the drafter's registration (the row's later units)");
    if (step.rows.size() != 1)
        return saguaro::model::Status::fail("hy4: a step takes one row - the engine runs one conversation "
                                            "at a time");
    if (step.tokens.empty()) return saguaro::model::Status::fail("hy4: the step's tokens are empty");
    std::string why;
    float* logits_out = logits_target(out.logits, p_->engine->vocab(), why);
    if (out.logits.rows != nullptr && logits_out == nullptr)
        return saguaro::model::Status::fail("hy4: decode: " + why);
    std::string err;
    if (!p_->engine->forward(&step.tokens[0], 1, step.rows[0].pos, logits_out != nullptr ? 1 : 0, logits_out,
                             err))
        return saguaro::model::Status::fail(err);
    if (logits_out == nullptr) out = saguaro::model::StepOut{};   // (no window to answer into: the
                                                                   // runtime's sampler drives it from P8)
    return {};
}

const Geometry& Hy4Model::geometry() const { return p_->geometry; }

const saguaro::model::ModelSpec& Hy4Model::spec() const { return p_->spec; }

}  // namespace saguaro::model::hy4