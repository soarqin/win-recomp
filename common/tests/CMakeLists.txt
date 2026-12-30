cmake_minimum_required(VERSION 3.24)
project(WindowsPortTests LANGUAGES C)
include("${CMAKE_CURRENT_LIST_DIR}/../port.cmake")
add_win32_port(pe_test pe_host.c)
