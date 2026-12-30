cmake_minimum_required(VERSION 3.24)
project(WindowsDependencies NONE)
get_filename_component(deps "${CMAKE_CURRENT_SOURCE_DIR}/../.work/deps" ABSOLUTE)
file(LOCK "${deps}/bootstrap.lock" GUARD PROCESS TIMEOUT 300)
file(STRINGS "${CMAKE_CURRENT_SOURCE_DIR}/pcrecomp.rev" revision LIMIT_COUNT 1)
execute_process(COMMAND "${WIN_PYTHON}" "${CMAKE_CURRENT_SOURCE_DIR}/checkout.py"
    https://github.com/soarqin/pcrecomp.git win-recomp "${revision}" "${deps}/pcrecomp"
    COMMAND_ERROR_IS_FATAL ANY)
