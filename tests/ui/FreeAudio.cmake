# SPDX-License-Identifier: GPL-2.0-or-later
# Audio mix of the free world (AP14): runs tests/ui/free_audio.txt offscreen with WEILER_AUDIO_WAV, then
# tools/freedata/soundreport.py checks the mix (no clipping, effects heard and known, no effect holding half of the
# effect energy).
# Variables: WEILER, DATA (free S2), SRC (source tree of the free data with the waves), WORK, SCRIPT, PYTHON, REPORT

if(NOT EXISTS "${DATA}/DATA/RESOURCE.DAT")
    message(STATUS "Game data not found in '${DATA}', skipping")
    return()
endif()
file(REMOVE_RECURSE "${WORK}")
file(MAKE_DIRECTORY "${WORK}/shots" "${WORK}/userdata")
file(WRITE "${WORK}/userdata/settings.ini" "tutorial.done=1\n")
set(ENV{WEILER_USERDATA} "${WORK}/userdata")
set(ENV{SDL_VIDEO_DRIVER} offscreen)
set(ENV{SDL_AUDIO_DRIVER} dummy)
set(ENV{WEILER_AUDIO_WAV} "${WORK}/mix.wav")
execute_process(COMMAND "${WEILER}" --data "${DATA}" --size 1080x2400 --scale 3 --script "${SCRIPT}"
                        --map DATA/MAPS4/VIERWIND.WLD --ais 1 --reveal
                WORKING_DIRECTORY "${WORK}" RESULT_VARIABLE rc OUTPUT_VARIABLE out ERROR_VARIABLE err TIMEOUT 900)
file(WRITE "${WORK}/output.log" "${out}\n${err}")
string(REGEX MATCHALL "(\\[script\\] FAIL|Could not start the game)[^\n]*" fails "${out}\n${err}")
if(NOT rc EQUAL 0 OR fails)
    string(REPLACE ";" "\n" fails "${fails}")
    message(FATAL_ERROR "${SCRIPT} failed (exit code ${rc}):\n${fails}\nLog: ${WORK}/output.log")
endif()
if(NOT EXISTS "${WORK}/mix.wav.events")
    message(FATAL_ERROR "No event list next to the mix (${WORK}/mix.wav.events)")
endif()
execute_process(COMMAND "${PYTHON}" -B "${REPORT}" mix "${WORK}/mix.wav" --src "${SRC}" --check
                RESULT_VARIABLE rc OUTPUT_VARIABLE report ERROR_VARIABLE err)
file(WRITE "${WORK}/report.txt" "${report}")
if(NOT rc EQUAL 0)
    message(FATAL_ERROR "Mix check failed:\n${report}${err}")
endif()
message(STATUS "${report}")
