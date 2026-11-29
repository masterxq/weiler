# SPDX-License-Identifier: GPL-2.0-or-later
# Structure inventory of the original game data: two runs give the same JSON, which equals the checked-in reference
# (data/free/reference/inventory.json); the originals pass "check" with the reference and the role map; a folder with
# a missing archive fails "check".
# Variables: DATATOOL (program), DATA (game data), WORK (work folder), REFERENCE (folder with inventory.json and
# roles.json)

if(NOT EXISTS "${DATA}/DATA/RESOURCE.DAT")
    message(STATUS "Game data not found in '${DATA}', skipping")
    return()
endif()
file(REMOVE_RECURSE "${WORK}")
file(MAKE_DIRECTORY "${WORK}")

foreach(run a b)
    execute_process(COMMAND "${DATATOOL}" inventory "${DATA}" -o "${WORK}/inventory_${run}.json"
                    RESULT_VARIABLE rc ERROR_VARIABLE err)
    if(NOT rc EQUAL 0)
        message(FATAL_ERROR "weiler-datatool inventory failed (${rc}):\n${err}")
    endif()
endforeach()
file(SHA256 "${WORK}/inventory_a.json" ha)
file(SHA256 "${WORK}/inventory_b.json" hb)
file(SHA256 "${REFERENCE}/inventory.json" href)
if(NOT ha STREQUAL hb)
    message(FATAL_ERROR "Inventory not deterministic")
endif()
if(NOT ha STREQUAL href)
    message(FATAL_ERROR "Inventory of '${DATA}' differs from ${REFERENCE}/inventory.json "
                        "(regenerate with: weiler-datatool inventory <S2> -o data/free/reference/inventory.json)")
endif()

# The reference must not contain pixel or color data
file(READ "${REFERENCE}/inventory.json" json)
foreach(forbidden "\"colors\"" "\"pixels\"" "\"palette\":" "\"data\"" "\"name\"")
    string(FIND "${json}" "${forbidden}" pos)
    if(NOT pos EQUAL -1)
        message(FATAL_ERROR "inventory.json contains ${forbidden}")
    endif()
endforeach()

execute_process(COMMAND "${DATATOOL}" check "${DATA}" --inventory "${REFERENCE}/inventory.json"
                        --roles "${REFERENCE}/roles.json"
                RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
if(NOT rc EQUAL 0)
    message(FATAL_ERROR "check of the original data failed (${rc}):\n${out}\n${err}")
endif()
string(REGEX MATCH "check: [^\n]*" summary "${out}")
message(STATUS "originals: ${summary}")

# Negative test: an incomplete copy (map graphics of the winter world missing, TEX5 replaced by TEX6, so the lava
# cycle referenced by greenland.lua is inactive) must fail
set(broken "${WORK}/broken")
file(COPY "${DATA}/GFX" DESTINATION "${broken}")
file(MAKE_DIRECTORY "${broken}/DATA")
file(GLOB items RELATIVE "${DATA}/DATA" "${DATA}/DATA/*")
foreach(item IN LISTS items)
    if(NOT item MATCHES "^(MAPS|MAPS2|MAPS3|MAPS4|WORLDS|MAP_2_Z.LST)$")
        file(COPY "${DATA}/DATA/${item}" DESTINATION "${broken}/DATA")
    endif()
endforeach()
file(COPY_FILE "${DATA}/GFX/TEXTURES/TEX6.LBM" "${broken}/GFX/TEXTURES/TEX5.LBM")
execute_process(COMMAND "${DATATOOL}" check "${broken}" --inventory "${REFERENCE}/inventory.json"
                RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
if(rc EQUAL 0)
    message(FATAL_ERROR "check accepted incomplete data:\n${out}")
endif()
foreach(expected "DATA/MAP_2_Z.LST: missing" "palette animation 11 of GFX/TEXTURES/TEX5.LBM is inactive"
                 "GFX/TEXTURES/TEX5.LBM #1: color cycle")
    string(FIND "${out}" "${expected}" pos)
    if(pos EQUAL -1)
        message(FATAL_ERROR "check did not report '${expected}':\n${out}")
    endif()
endforeach()
file(REMOVE_RECURSE "${broken}")
