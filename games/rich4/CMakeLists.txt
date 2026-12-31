add_win32_port(Rich4Port src/host.c src/window.c src/draw.c src/media.c)
target_link_libraries(Rich4Port PRIVATE user32 gdi32 winmm dsound)
target_link_options(Rich4Port PRIVATE -Wl,--stack,33554432)
configure_file("${GENERATED}/mem_image.bin" "${CMAKE_RUNTIME_OUTPUT_DIRECTORY}/mem_image.bin" COPYONLY)
