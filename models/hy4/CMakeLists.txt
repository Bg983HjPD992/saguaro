# models/hy4/CMakeLists.txt - the Hy4 family (Tencent's Hy4-flash's engine; PLAN-p7-hy4-port-1
# unit 1): the ARCH 3 declaration (hy4_spec.hpp - pure), the Model implementation over today's engine
# (hy4_runtime.cpp) and the registration (register.cpp). The runtime Model and the registration compile
# into maya-hy4 - the root CMakeLists adds them there (target_sources), since the Model implementation
# needs the engine's objects. What is here: the family's two CPU tests (the declaration's arithmetic +
# the Ledger route), no GPU, no engine.
if(MAYA_BUILD_TESTS)
  # the declaration: the state parts, the caps, the compiled answer_reserve, the KV arithmetic (the
  # engine's kv_rb / kv_q8_row_bytes / the pool's rows re-derived), the pack's hy4.txt parser -
  # synthetic geometry + a fixture hy4.txt (no GPU, no engine, no pack)
  add_executable(hy4_spec_test tests/hy4_spec_test.cpp)
  # the declaration's headers reach the runtime's seats through saguaro/model/model.hpp (the planner's
  # verdict, the exec plan, the sampler's window type) - the include seats the runtime targets carry
  target_include_directories(hy4_spec_test PRIVATE ${PROJECT_SOURCE_DIR}/models
                           ${PROJECT_SOURCE_DIR}/include ${PROJECT_SOURCE_DIR}/runtime/mem/include
                           ${PROJECT_SOURCE_DIR}/runtime/exec/include ${PROJECT_SOURCE_DIR}/runtime/sample/include)
  target_link_libraries(hy4_spec_test PRIVATE maya_warnings)
  add_test(NAME hy4_spec_test COMMAND hy4_spec_test)

  # the Ledger route (src/hy4/hy4_mem_route.hpp): the record/un-record pairing against the Ledger
  # (the owner rows, the per-slot backed bytes, the ambient scope's tag) - no GPU, no engine (the fake
  # is the route's own refusing backend; the pointers are integers, never touched)
  add_executable(hy4_mem_route_test tests/hy4_mem_route_test.cpp)
  target_include_directories(hy4_mem_route_test PRIVATE ${PROJECT_SOURCE_DIR}/src/hy4
                           ${PROJECT_SOURCE_DIR}/runtime/mem/include ${PROJECT_SOURCE_DIR}/include)
  target_link_libraries(hy4_mem_route_test PRIVATE maya_warnings)
  add_test(NAME hy4_mem_route_test COMMAND hy4_mem_route_test)
endif()