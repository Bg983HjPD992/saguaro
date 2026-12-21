// models/hy4/hy4_runtime.hpp - the Hy4 family's Model (ref/ARCH-saguaro.md 3; PLAN-p7-hy4-port-1
// unit 1): today's engine behind the plug-in interface. bind() loads the engine as it loads today -
// its own memory recorded through the Ledger route (src/hy4/hy4_mem_route.hpp) - and prefill()/decode()
// call the engine's forward() unchanged: today's Hy4 decode/prefill kernels, byte for byte (the plan's
// "with today's kernels called unchanged").
//
// What unit 1 does NOT do (the row's later units, per DESIGN-p7-mm3-hy4.md's Hy4-2): the planner-sized
// bind (no allocation inside - ARCH 3's bind contract), the claims and the Broker growth (conv-owned
// K/V), the HostArena / DeviceArena (the elastic K/V), the Residency + the mem loan (the expert tails),
// the ReadPipeline, the drafter's registration through Model::drafter(), and the switch-over of the
// engine path: the old path (hy4_main.cpp's loops) stays the default until the later units and the
// card gates (G2/G3 + GM + GS - the manager's). Nothing in the tree calls this class yet; it is
// registered (models/hy4/register.cpp) and linked into maya-hy4, and the engine path is untouched.
//
// The engine runs ONE conversation at a time (its READY carries no multi=, serve/models.py's "no
// parallel"): decode() takes a step of one row and refuses more (the step's rows are the runtime's
// admission's from unit 2's claims); width > 1 (a verify window) is refused until the drafter's
// registration lands.
#pragma once

#include "saguaro/model/model.hpp"

#include <memory>
#include <span>
#include <string>

namespace hy4 {
class Model;   // the engine's interface (src/hy4/hy4_model.hpp); complete only in the .cpp
}

namespace saguaro::model::hy4 {

struct Geometry;   // models/hy4/hy4_spec.hpp

class Hy4Model final : public saguaro::model::Model {
public:
    explicit Hy4Model(const saguaro::model::ModelConfig& cfg);
    ~Hy4Model() override;
    Hy4Model(const Hy4Model&) = delete;
    Hy4Model& operator=(const Hy4Model&) = delete;

    // ARCH 3's bind(): unit 1 loads the engine as it loads today (its own memory through the route);
    // the plan/exec facts are kept for the later units (nothing reads them yet). The planner-sized
    // bind - weights into buffers the planner allocated, no allocation inside - is the later unit's.
    saguaro::model::Status bind(const saguaro::model::Model::BindInput& in) override;

    // One read chunk for one conversation: the engine's forward() on the row's conversation. Unit 1's
    // mapping: SeqView.conv names the engine's one conversation (the runtime's admission owns the
    // mapping from unit 2); the chunk's last position's logits go to ctx.logits when it is set and
    // host-accessible (the engine's logits_out is host memory - a device window waits for the
    // sampler's device backend, P8).
    saguaro::model::Status prefill(const saguaro::model::SeqView& row, std::span<const int32_t> chunk,
                                   saguaro::model::ReadCtx& ctx) override;

    // THE shared step (SCHED-1): the engine's forward() - one token into the step's one row, at its
    // position. A step of more than one row is refused (the engine is solo); width > 1 (verify
    // windows) is refused until the drafter's registration lands; the logits window is the runtime's
    // (ARCH 3.1) - written when it is set and host-accessible, else the step answers default.
    saguaro::model::Status decode(const saguaro::model::Step& step, saguaro::model::StepOut& out) override;

    // The family's declaration (the geometry the pack gave; models/hy4/hy4_spec.hpp).
    const Geometry& geometry() const;
    const saguaro::model::ModelSpec& spec() const;

private:
    struct Impl;
    std::unique_ptr<Impl> p_;
};

}  // namespace saguaro::model::hy4