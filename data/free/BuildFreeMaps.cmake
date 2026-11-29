# SPDX-License-Identifier: GPL-2.0-or-later
# Free game world: maps. tools/freedata/mapgen.py turns the map descriptions (data/free/maps/*.json) into layer folders,
# weiler-datatool map writes and checks the WLD files. Output: WORK/out/<target> (targets from mapgen's maps.txt,
# relative to the free folder: S2/DATA/MAPS4/*.WLD, campaigns/<id>/*.WLD), copied by BuildFreeData.cmake.
# Variables: PYTHON, DATATOOL, TOOLS (tools/freedata), SPECDIR (data/free/maps), RTTR, WORK, STAMP

function(run what)
    execute_process(COMMAND ${ARGN} RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
    if(NOT rc EQUAL 0)
        message(FATAL_ERROR "Free game world: ${what} failed (${rc}):\n${out}\n${err}")
    endif()
    # Only the summary lines: the full output is printed on failure
    string(REGEX MATCHALL "(mapgen|map): [^\n]*" lines "${out}")
    foreach(line IN LISTS lines)
        message(STATUS "${line}")
    endforeach()
endfunction()

file(REMOVE_RECURSE "${WORK}")
file(GLOB specs "${SPECDIR}/*.json")
list(SORT specs)
run(mapgen "${PYTHON}" -B "${TOOLS}/mapgen.py" --out "${WORK}/layers" ${specs})
file(STRINGS "${WORK}/layers/maps.txt" maps)
foreach(line IN LISTS maps)
    string(REPLACE " " ";" parts "${line}")
    list(GET parts 0 id)
    list(GET parts 1 target)
    run("map ${id}" "${DATATOOL}" map "${WORK}/layers/${id}" "${WORK}/out/${target}" --rttr "${RTTR}")
endforeach()
file(WRITE "${STAMP}" "${maps}\n")
