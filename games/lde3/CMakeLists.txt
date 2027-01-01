if(NOT MSVC OR NOT CMAKE_SIZEOF_VOID_P EQUAL 4)
    message(FATAL_ERROR "LDE3 requires the Win32 MSVC native32 bridge")
endif()
set(runtime "${PC}/runtime")
include("${PC}/cmake/pcrecomp_gen.cmake")
set(PCRECOMP_GEN_OPT ON)
add_executable(LDE3Port src/host.c src/storage.c src/replay.c
    "${runtime}/native32/native32.c" "${runtime}/recomp32/image_loader.c"
    "${runtime}/recomp32/recomp_trace.c" "${runtime}/replay/replay.c")
pcrecomp_gen_sources(LDE3Port DIR "${GENERATED}/src")
# The 0x4ECBE0 HTML exporter dominates MSVC optimisation time.
set_property(SOURCE "${GENERATED}/src/recomp_0021.c" APPEND PROPERTY COMPILE_OPTIONS /Od)
target_include_directories(LDE3Port PRIVATE "${GENERATED}/src"
    "${runtime}/recomp32" "${runtime}/native32" "${runtime}/replay")
target_compile_definitions(LDE3Port PRIVATE RECOMP_LOCAL_REGS)
target_compile_options(LDE3Port PRIVATE /MP8 /bigobj /utf-8)
if(WIN_COVERAGE)
    set_property(SOURCE ${PCRECOMP_GEN_SOURCES} APPEND PROPERTY COMPILE_DEFINITIONS RECOMP_TRACE)
endif()
target_link_options(LDE3Port PRIVATE /BASE:0x30000000 /STACK:262144 /NXCOMPAT)
target_link_libraries(LDE3Port PRIVATE user32 gdi32 winmm ole32 advapi32 comctl32)
configure_file("${GENERATED}/mem_image.bin" "${CMAKE_RUNTIME_OUTPUT_DIRECTORY}/mem_image.bin" COPYONLY)
