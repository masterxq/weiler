# SPDX-License-Identifier: GPL-2.0-or-later
# Packer of the free game world: "weiler-datatool selftest" packs synthetic source trees in all formats and compares
# them after loading with libsiedler2 (BOB via getBody/getOverlay, copy rules, rejected inputs). The command line
# "pack" on the same source tree must give byte-identical files. With DATA (original game data) every original
# archive is also written with the writers of the packer and compared after loading (nothing of it is kept).
# Variables: DATATOOL (program), WORK (work folder), ORIGINAL (1: round trip of the game data in DATA instead)

if(ORIGINAL)
    if(NOT EXISTS "${DATA}/DATA/RESOURCE.DAT")
        message(STATUS "Game data not found in '${DATA}', skipping")
        return()
    endif()
    file(REMOVE_RECURSE "${WORK}")
    execute_process(COMMAND "${DATATOOL}" selftest --work "${WORK}" --original "${DATA}"
                    RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
    if(NOT rc EQUAL 0)
        message(FATAL_ERROR "selftest with the original data failed (${rc}):\n${out}\n${err}")
    endif()
    string(REGEX MATCH "original round trip: [^\n]*" summary "${out}")
    message(STATUS "${summary}")
    return()
endif()

file(REMOVE_RECURSE "${WORK}")
execute_process(COMMAND "${DATATOOL}" selftest --work "${WORK}" --keep
                RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
if(NOT rc EQUAL 0)
    message(FATAL_ERROR "selftest failed (${rc}):\n${out}\n${err}")
endif()
string(REGEX MATCH "selftest: [^\n]*" summary "${out}")
message(STATUS "${summary}")

execute_process(COMMAND "${DATATOOL}" pack "${WORK}/src" "${WORK}/cli" --inventory "${WORK}/inventory.json"
                RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
if(NOT rc EQUAL 0)
    message(FATAL_ERROR "weiler-datatool pack failed (${rc}):\n${out}\n${err}")
endif()
file(GLOB_RECURSE files RELATIVE "${WORK}/out" "${WORK}/out/*")
file(GLOB_RECURSE cliFiles RELATIVE "${WORK}/cli" "${WORK}/cli/*")
list(LENGTH files n)
if(n EQUAL 0 OR NOT files STREQUAL cliFiles)
    message(FATAL_ERROR "pack wrote other files than the selftest:\n${files}\n${cliFiles}")
endif()
foreach(f IN LISTS files)
    file(SHA256 "${WORK}/out/${f}" a)
    file(SHA256 "${WORK}/cli/${f}" b)
    if(NOT a STREQUAL b)
        message(FATAL_ERROR "${f} differs between the selftest and the command line pack")
    endif()
endforeach()
message(STATUS "command line pack: ${n} files identical")
file(REMOVE_RECURSE "${WORK}")
