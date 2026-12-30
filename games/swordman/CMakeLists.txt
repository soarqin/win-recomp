add_win32_port(SwordmanPort src/host.c src/window.c src/media.c)
target_link_libraries(SwordmanPort PRIVATE user32 gdi32 winmm)
target_link_options(SwordmanPort PRIVATE -Wl,--stack,33554432)
configure_file("${GENERATED}/mem_image.bin" "${CMAKE_RUNTIME_OUTPUT_DIRECTORY}/mem_image.bin" COPYONLY)
