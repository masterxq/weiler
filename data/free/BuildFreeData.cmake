# SPDX-License-Identifier: GPL-2.0-or-later
# Free game world, last build step: pack the source tree into the game data folder, copy the maps, check the result
# against the reference (errors fail the build), copy license and readme.
# Variables: DATATOOL, SRC (source tree), OUT (free folder, gets S2/), REF (data/free/reference), RTTR, DOCS
# (data/free), MAPS (maps written by BuildFreeMaps.cmake, laid out like OUT), STAMP

string(TIMESTAMP t0 "%s")
function(run what)
    execute_process(COMMAND ${ARGN} RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
    if(NOT rc EQUAL 0)
        message(FATAL_ERROR "Free game world: ${what} failed (${rc}):\n${out}\n${err}")
    endif()
    # Only the summary lines: the full output is printed on failure
    string(REGEX MATCHALL "(pack|check): [^\n]*" lines "${out}")
    foreach(line IN LISTS lines)
        message(STATUS "${line}")
    endforeach()
endfunction()

# pack does not remove stale files: start from an empty folder (theme/ and languages/ are made by other rules)
file(REMOVE_RECURSE "${OUT}/S2")
file(MAKE_DIRECTORY "${OUT}")
run(pack "${DATATOOL}" pack "${SRC}" "${OUT}/S2" --inventory "${REF}/inventory.json" --roles "${REF}/roles.json")
# Maps (written by BuildFreeMaps.cmake): free play maps into S2/DATA/MAPS4, campaign maps into campaigns/<id>
file(COPY "${MAPS}/" DESTINATION "${OUT}")
run(check "${DATATOOL}" check "${OUT}/S2" --inventory "${REF}/inventory.json" --roles "${REF}/roles.json"
    --rttr "${RTTR}")
file(COPY "${DOCS}/LICENSE" "${DOCS}/README.md" DESTINATION "${OUT}")
string(TIMESTAMP t1 "%s")
math(EXPR secs "${t1} - ${t0}")
file(WRITE "${STAMP}" "packed in ${secs} s\n")
