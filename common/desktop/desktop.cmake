find_package(PkgConfig REQUIRED)
pkg_check_modules(SDL REQUIRED IMPORTED_TARGET sdl2 SDL2_ttf fontconfig)
find_path(WINE_HEADERS windows.h PATH_SUFFIXES wine/wine/windows wine/windows
    HINTS "${PROJECT_SOURCE_DIR}/.work/deps/wine-dev/usr/include" REQUIRED)
add_library(portable_desktop STATIC "${desktop}/user.c" "${desktop}/gdi.c"
    "${desktop}/files.c" "${desktop}/audio.c" "${desktop}/sdl.c")
target_include_directories(portable_desktop SYSTEM PUBLIC "${WINE_HEADERS}")
target_compile_definitions(portable_desktop PUBLIC WIN32_LEAN_AND_MEAN WINE_UNIX_LIB _GNU_SOURCE)
target_link_libraries(portable_desktop PRIVATE PkgConfig::SDL)
if(BUILD_TESTING)
    add_executable(desktop_test EXCLUDE_FROM_ALL "${PROJECT_SOURCE_DIR}/common/tests/desktop.c")
    target_compile_options(desktop_test PRIVATE -UNDEBUG)
    target_link_libraries(desktop_test PRIVATE portable_desktop)
endif()
