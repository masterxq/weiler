# SPDX-License-Identifier: GPL-2.0-or-later
# Names of the free game world: data/free/theme/names.tsv names every building, ware and job type of the core,
# every themed text and its ship names in German and English (weiler-datatool names, also with broken copies that must fail), the
# message overrides pass msgfmt -c and only override messages that exist, the built world carries the names and the
# catalog with them (free/theme/names.tsv, free/languages/rttr-de.mo).
# Variables: DATATOOL, NAMES (names.tsv), PO (spandorf-de.po), CORE_PO (rttr-de.po and weiler-de.po, ";"-list), FREE
# (built free folder), WORK, MSGFMT, MSGUNFMT (may be empty)

file(REMOVE_RECURSE "${WORK}")
file(MAKE_DIRECTORY "${WORK}")

function(run_names tsv expect_ok expect_text)
    execute_process(COMMAND "${DATATOOL}" names "${tsv}" --po "${WORK}/names-de.po" RESULT_VARIABLE rc
                    OUTPUT_VARIABLE out ERROR_VARIABLE err)
    if(expect_ok AND NOT rc EQUAL 0)
        message(FATAL_ERROR "names ${tsv} failed (${rc}):\n${out}${err}")
    elseif(NOT expect_ok AND rc EQUAL 0)
        message(FATAL_ERROR "names ${tsv} should fail:\n${out}")
    endif()
    string(FIND "${out}" "${expect_text}" pos)
    if(pos EQUAL -1)
        message(FATAL_ERROR "names ${tsv}: '${expect_text}' expected in:\n${out}${err}")
    endif()
    message(STATUS "names ${tsv}: ${expect_text}")
endfunction()

# Broken copies first (the good run writes the PO file used below)
file(READ "${NAMES}" tsv)
string(REPLACE "building\tWoodcutter\tFällerhütte\tFeller's Hut\n" "" broken "${tsv}")
file(WRITE "${WORK}/missing.tsv" "${broken}")
run_names("${WORK}/missing.tsv" FALSE "missing building 'Woodcutter'")
string(REPLACE "ware\tBeer\tBrause\tFizz\n" "ware\tBeer\tBrause\t\n" broken "${tsv}")
file(WRITE "${WORK}/noen.tsv" "${broken}")
run_names("${WORK}/noen.tsv" FALSE "ware 'Beer' needs a German and an English name")
file(WRITE "${WORK}/unknown.tsv" "${tsv}job\tAstronaut\tRaumfahrer\tAstronaut\n")
run_names("${WORK}/unknown.tsv" FALSE "unknown job 'Astronaut'")
file(WRITE "${WORK}/twice.tsv" "${tsv}text\tCoins\tMünzen\tCoins\n")
run_names("${WORK}/twice.tsv" FALSE "text 'Coins' repeated")
file(WRITE "${WORK}/ship.tsv" "${tsv}ship\t1\tKorken\tCork\n")
run_names("${WORK}/ship.tsv" FALSE "ship '1' repeated")
run_names("${NAMES}" TRUE " ships, 0 problems")

# msgfmt -c without errors or warnings
foreach(po IN ITEMS "${PO}" "${WORK}/names-de.po")
    execute_process(COMMAND "${MSGFMT}" -c -o "${WORK}/check.mo" "${po}" RESULT_VARIABLE rc OUTPUT_VARIABLE out
                    ERROR_VARIABLE err)
    if(NOT rc EQUAL 0 OR NOT err STREQUAL "")
        message(FATAL_ERROR "msgfmt -c ${po} (${rc}):\n${out}${err}")
    endif()
endforeach()
message(STATUS "msgfmt -c: ok")

# Every override names a message of the core translations, none is also a generated name
set(core "")
foreach(f IN LISTS CORE_PO)
    file(READ "${f}" c)
    string(APPEND core "${c}")
endforeach()
file(READ "${WORK}/names-de.po" generated)
file(STRINGS "${PO}" ids REGEX "^msgid \"..*\"$")
list(LENGTH ids n)
if(n EQUAL 0)
    message(FATAL_ERROR "no messages in ${PO}")
endif()
foreach(id IN LISTS ids)
    string(FIND "${core}" "\n${id}\n" pos)
    if(pos EQUAL -1)
        message(FATAL_ERROR "${PO}: ${id} is no message of the core translations")
    endif()
    string(FIND "${generated}" "\n${id}\n" pos)
    if(NOT pos EQUAL -1)
        message(FATAL_ERROR "${PO}: ${id} is also a generated name")
    endif()
endforeach()
message(STATUS "${n} overrides of core messages")

# The built world
execute_process(COMMAND "${CMAKE_COMMAND}" -E compare_files "${NAMES}" "${FREE}/theme/names.tsv" RESULT_VARIABLE rc)
if(NOT rc EQUAL 0)
    message(FATAL_ERROR "${FREE}/theme/names.tsv differs from ${NAMES}")
endif()
if(MSGUNFMT)
    execute_process(COMMAND "${MSGUNFMT}" "${FREE}/languages/rttr-de.mo" RESULT_VARIABLE rc OUTPUT_VARIABLE mo
                    ERROR_VARIABLE err)
    if(NOT rc EQUAL 0)
        message(FATAL_ERROR "msgunfmt ${FREE}/languages/rttr-de.mo (${rc}): ${err}")
    endif()
    # A generated name, an override, a message of Weiler (informal address), one of RTTR
    foreach(pair "Woodcutter|Fällerhütte" "Woodchopper|Fäller" "Water|Wasser"
                 "New storehouse finished|Ein Vorratshaus ist fertig"
                 "Lost land by this building|Durch dieses Gebäude hast du Land verloren"
                 "Military building occupied|Militärgebäude besetzt")
        string(REPLACE "|" ";" pair "${pair}")
        list(GET pair 0 id)
        list(GET pair 1 str)
        string(FIND "${mo}" "msgid \"${id}\"\nmsgstr \"${str}\"" pos)
        if(pos EQUAL -1)
            message(FATAL_ERROR "${FREE}/languages/rttr-de.mo: \"${id}\" is not \"${str}\"")
        endif()
    endforeach()
    message(STATUS "catalog of the free world: ok")
endif()
