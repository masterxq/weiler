# SPDX-License-Identifier: GPL-2.0-or-later
# Campaign of the free world (data/free/campaigns/spandorf): every mission starts by weiler-headless --mission with
# player 0 played by an AI. The script loads, the first mission statement comes, 20 game minutes pass without a
# script error (the game stops on one), the AI reaches the first goal of chapter 1. The game is saved and loaded
# again: the script state (active goal) survives and the mission continues.
# Variables: HEADLESS (program), DATA (free S2 folder), WORK (work folder)

if(NOT EXISTS "${DATA}/FREEDATA.INI")
    message(FATAL_ERROR "Free game world not found in '${DATA}'")
endif()
file(REMOVE_RECURSE "${WORK}")
file(MAKE_DIRECTORY "${WORK}")
set(ENV{WEILER_USERDATA} "${WORK}/userdata")

function(run outVar)
    execute_process(COMMAND "${HEADLESS}" --data "${DATA}" ${ARGN}
                    RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err)
    if(NOT rc EQUAL 0 OR "${out}${err}" MATCHES "Lua error|Game stopped")
        message(FATAL_ERROR "weiler-headless ${ARGN} failed (${rc}):\n${out}\n${err}")
    endif()
    set(${outVar} "${out}" PARENT_SCOPE)
endfunction()

# Mission index, title, goals the AI must reach in 20 minutes
foreach(mission "0;SP01;1" "1;SP02;0")
    list(GET mission 0 idx)
    list(GET mission 1 name)
    list(GET mission 2 goals)
    run(out --mission spandorf:${idx} --seed 5 --minutes 20 --save "${WORK}/${name}.sav")
    if(NOT out MATCHES "\\[mission\\] GF 0 statement")
        message(FATAL_ERROR "${name}: no mission statement at the start:\n${out}")
    endif()
    if(NOT out MATCHES "Spandorf ${name}: start, step 1")
        message(FATAL_ERROR "${name}: the script did not start:\n${out}")
    endif()
    string(REGEX MATCHALL "Spandorf ${name}: goal [0-9]+ reached" reached "${out}")
    list(LENGTH reached n)
    if(n LESS goals)
        message(FATAL_ERROR "${name}: ${n} goals reached in 20 minutes, expected ${goals}:\n${out}")
    endif()
    math(EXPR step "${n} + 1")
    # Load the savegame: the script continues with the same goal and reminds the player of it
    run(loaded --load "${WORK}/${name}.sav" --minutes 2)
    if(NOT loaded MATCHES "Spandorf ${name}: start, step ${step}[^0-9]" OR NOT loaded MATCHES "\\[mission\\] GF [0-9]+ statement")
        message(FATAL_ERROR "${name}: after loading the script is not at step ${step}:\n${loaded}")
    endif()
    message(STATUS "${name}: ${n} goals in 20 minutes, loaded at step ${step}")
endforeach()
