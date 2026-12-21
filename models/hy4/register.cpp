// models/hy4/register.cpp - the Hy4 family's registration (ARCH 3: "models/<family>/register.cpp";
// PLAN-p7-hy4-port-1 unit 1). The family registers with its describe() and factory; nothing in the
// engine path calls the registry yet - the old path (hy4_main.cpp's loops) stays the default until
// the row's later units and the card gates (the plan's "behind the existing engine path").
#include "saguaro/model/model.hpp"

#include "hy4/hy4_runtime.hpp"
#include "hy4/hy4_spec.hpp"

namespace {

saguaro::model::ModelSpec describe_hy4(const saguaro::model::ModelConfig& cfg) {
    // The spec from the pack's text geometry (models/hy4/hy4_spec.hpp). The pack's sizing - the
    // experts' and the weights' bytes from the tensors, the rings' from the engine's layout - is the
    // later unit's --describe/--plan; until then the unsized fields carry 0 and describe() says so in
    // the JSON.
    std::string err;
    saguaro::model::hy4::Geometry g = saguaro::model::hy4::geometry_from_hy4_txt(cfg.pack, err);
    if (!err.empty()) {
        // describe() is total (ARCH 3: pure, no failure path of its own): the empty geometry declares
        // the shape with zeros; the CLI (the later unit) names the err.
    }
    return saguaro::model::hy4::describe(g);
}

std::unique_ptr<saguaro::model::Model> factory_hy4(const saguaro::model::ModelConfig& cfg) {
    return std::make_unique<saguaro::model::hy4::Hy4Model>(cfg);
}

// The registrar runs at binary start (the object is linked into maya-hy4 by the root CMakeLists).
const struct Registrar {
    Registrar() { saguaro::model::register_family("hy4", &describe_hy4, &factory_hy4); }
} registrar;

}  // namespace