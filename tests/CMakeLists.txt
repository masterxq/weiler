# SPDX-License-Identifier: GPL-2.0-or-later

set(WEILER_TEST_DATA "$ENV{WEILER_DATA}" CACHE PATH "Original game data for the tests (tests are skipped without)")

add_test(NAME headless_determinism
    COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_TEST_DATA}
            -DWORK=${CMAKE_CURRENT_BINARY_DIR}/headless -DMAP=DATA/MAPS4/KARTE01.WLD -DMINUTES=30
            -P ${CMAKE_CURRENT_SOURCE_DIR}/HeadlessDeterminism.cmake)
set_tests_properties(headless_determinism PROPERTIES FIXTURES_SETUP savegame)

# Damaged savegames and maps must be rejected with an error (or play), never crash
add_test(NAME damaged_files
    COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_TEST_DATA}
            -DWORK=${CMAKE_CURRENT_BINARY_DIR}/damaged -DSAVE=${CMAKE_CURRENT_BINARY_DIR}/headless/a.sav
            -P ${CMAKE_CURRENT_SOURCE_DIR}/DamagedFiles.cmake)
set_tests_properties(damaged_files PROPERTIES FIXTURES_REQUIRED savegame)

# Workers outside their own territory (warehouse sends out without a target warehouse)
add_test(NAME foreign_figures
    COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_TEST_DATA}
            -DWORK=${CMAKE_CURRENT_BINARY_DIR}/foreign -P ${CMAKE_CURRENT_SOURCE_DIR}/ForeignFigures.cmake)

# Game recordings: playback gives the same game, only the newest 5 are kept
add_test(NAME replay
    COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_TEST_DATA}
            -DWORK=${CMAKE_CURRENT_BINARY_DIR}/replay -P ${CMAKE_CURRENT_SOURCE_DIR}/Replay.cmake)

# weiler-pack-data with a fake game folder (needs no game data)
add_test(NAME pack_data
    COMMAND ${CMAKE_COMMAND} -DPACKER=${PROJECT_SOURCE_DIR}/tools/weiler-pack-data
            -DLIST=${PROJECT_SOURCE_DIR}/data/gamedata.list -DWORK=${CMAKE_CURRENT_BINARY_DIR}/pack_data
            -P ${CMAKE_CURRENT_SOURCE_DIR}/PackData.cmake)

# Free game world: the role map covers every index of the reference inventory (needs no game data)
add_test(NAME datatool_roles
    COMMAND $<TARGET_FILE:weiler-datatool> check --inventory ${PROJECT_SOURCE_DIR}/data/free/reference/inventory.json
            --roles ${PROJECT_SOURCE_DIR}/data/free/reference/roles.json)
set_tests_properties(datatool_roles PROPERTIES PASS_REGULAR_EXPRESSION "check: 0 errors")

# Free game world: the inventory of the original data equals the checked-in reference, the originals pass the check
add_test(NAME datatool_inventory_original
    COMMAND ${CMAKE_COMMAND} -DDATATOOL=$<TARGET_FILE:weiler-datatool> -DDATA=${WEILER_TEST_DATA}
            -DWORK=${CMAKE_CURRENT_BINARY_DIR}/datatool_inventory -DREFERENCE=${PROJECT_SOURCE_DIR}/data/free/reference
            -P ${CMAKE_CURRENT_SOURCE_DIR}/DatatoolInventory.cmake)

# Free game world: packer and BOB/DAT/IDX writers (synthetic data, needs no game data)
add_test(NAME datatool_selftest
    COMMAND ${CMAKE_COMMAND} -DDATATOOL=$<TARGET_FILE:weiler-datatool> -DWORK=${CMAKE_CURRENT_BINARY_DIR}/datatool_selftest
            -P ${CMAKE_CURRENT_SOURCE_DIR}/DatatoolSelftest.cmake)
set_tests_properties(datatool_selftest PROPERTIES PASS_REGULAR_EXPRESSION "command line pack: [0-9]+ files identical")

# Free game world: the writers reproduce every original archive (only with game data, nothing of it is kept)
add_test(NAME datatool_roundtrip_original
    COMMAND ${CMAKE_COMMAND} -DDATATOOL=$<TARGET_FILE:weiler-datatool> -DORIGINAL=1 -DDATA=${WEILER_TEST_DATA}
            -DWORK=${CMAKE_CURRENT_BINARY_DIR}/datatool_roundtrip -P ${CMAKE_CURRENT_SOURCE_DIR}/DatatoolSelftest.cmake)

# Free game world (build/freedata/free/S2, built with WEILER_FREE_DATA): the same headless tests on the free data and
# its free play map; they need no original data and run in CI
get_property(WEILER_FREE_GAME_DATA GLOBAL PROPERTY WEILER_FREE_GAME_DATA)
if(WEILER_FREE_GAME_DATA)
    set(_free_map DATA/MAPS4/VIERWIND.WLD)
    add_test(NAME free_check
        COMMAND $<TARGET_FILE:weiler-datatool> check ${WEILER_FREE_GAME_DATA}
                --inventory ${PROJECT_SOURCE_DIR}/data/free/reference/inventory.json
                --roles ${PROJECT_SOURCE_DIR}/data/free/reference/roles.json
                --rttr ${PROJECT_SOURCE_DIR}/third_party/rttr/data/RTTR --free)
    set_tests_properties(free_check PROPERTIES PASS_REGULAR_EXPRESSION "check: 0 errors")
    add_test(NAME free_headless_determinism
        COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/free_headless -DMAP=${_free_map} -DMINUTES=30
                -P ${CMAKE_CURRENT_SOURCE_DIR}/HeadlessDeterminism.cmake)
    set_tests_properties(free_headless_determinism PROPERTIES FIXTURES_SETUP free_savegame)
    add_test(NAME free_damaged_files
        COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/free_damaged -DSAVE=${CMAKE_CURRENT_BINARY_DIR}/free_headless/a.sav
                -DMAP=${_free_map} -P ${CMAKE_CURRENT_SOURCE_DIR}/DamagedFiles.cmake)
    set_tests_properties(free_damaged_files PROPERTIES FIXTURES_REQUIRED free_savegame)
    add_test(NAME free_foreign_figures
        COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/free_foreign -DMAP=${_free_map}
                -P ${CMAKE_CURRENT_SOURCE_DIR}/ForeignFigures.cmake)
    add_test(NAME free_replay
        COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/free_replay -DMAP=${_free_map} -DMAP2=${_free_map}
                -P ${CMAKE_CURRENT_SOURCE_DIR}/Replay.cmake)
    # All maps of the free world: AI on every position, deterministic, fair start (Vier Winde), seafaring (Zwei Ufer)
    add_test(NAME free_maps
        COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/free_maps -P ${CMAKE_CURRENT_SOURCE_DIR}/FreeMaps.cmake)
    # Campaign of the free world: both missions start headless (player 0 as AI), run 20 minutes without script
    # errors, survive saving and loading
    add_test(NAME free_missions
        COMMAND ${CMAKE_COMMAND} -DHEADLESS=$<TARGET_FILE:weiler-headless> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/free_missions -P ${CMAKE_CURRENT_SOURCE_DIR}/FreeMissions.cmake)
    # Interface on the free data (label ui): world, figures, build ring, placing and connecting a building
    add_test(NAME free_ui_smoke
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/free_smoke -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/free_smoke.txt
                -DSIZE=1080x2400 "-DARGS=--map|${_free_map}|--ais|1" -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/RunScript.cmake)
    set_tests_properties(free_ui_smoke PROPERTIES LABELS ui)
    # Every building type of the free world placed by the test hook "game place", building sites, close-ups (label ui)
    add_test(NAME free_ui_buildings
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/free_buildings
                -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/free_buildings.txt
                -DSIZE=1080x2400 "-DARGS=--map|${_free_map}|--ais|1|--reveal" -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/RunScript.cmake)
    set_tests_properties(free_ui_buildings PROPERTIES LABELS ui)
    # Work and fight animations of the free world, found with the test hook "game seek" (label ui)
    add_test(NAME free_ui_work
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/free_work
                -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/free_work.txt
                -DSIZE=1080x2400 "-DARGS=--map|${_free_map}|--ais|1|--reveal" -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/RunScript.cmake)
    set_tests_properties(free_ui_work PROPERTIES LABELS ui)
    # Audio mix of the free world written by the test mode, checked by tools/freedata/soundreport.py (label ui)
    get_property(_free_report_python GLOBAL PROPERTY WEILER_FREE_PYTHON)
    add_test(NAME free_ui_audio
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_FREE_GAME_DATA}
                -DSRC=${CMAKE_BINARY_DIR}/freedata/src -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/free_audio
                -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/free_audio.txt -DPYTHON=${_free_report_python}
                -DREPORT=${PROJECT_SOURCE_DIR}/tools/freedata/soundreport.py
                -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/FreeAudio.cmake)
    set_tests_properties(free_ui_audio PROPERTIES LABELS ui)
    # Campaign of the free world played through in the interface with test hooks: goal messages, chapter progress,
    # boatyard, expedition and colony by the sheets of the interface (label ui)
    add_test(NAME free_ui_campaign
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/free_campaign
                -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/free_campaign.txt -DSIZE=1080x2400
                -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/RunScript.cmake)
    set_tests_properties(free_ui_campaign PROPERTIES LABELS ui)
    # No original data: the free world is offered, chosen, remembered (needs no original data)
    add_test(NAME ui_datasetup_free
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DFREE=${WEILER_FREE_GAME_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/datasetup_free -DSCRIPTS=${CMAKE_CURRENT_SOURCE_DIR}/ui
                -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/DataSetup.cmake)
    set_tests_properties(ui_datasetup_free PROPERTIES LABELS ui)
    # Original data and free world: switching in the settings and in a running game (needs the original data)
    add_test(NAME ui_free_switch
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_TEST_DATA}
                -DFREE=${WEILER_FREE_GAME_DATA} -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/free_switch
                -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/free_switch.txt -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/FreeSwitch.cmake)
    set_tests_properties(ui_free_switch PROPERTIES LABELS ui)
    # Names of the free world: complete names.tsv, valid message overrides, catalog and names in the built world
    find_program(MSGFMT_EXECUTABLE msgfmt)
    find_program(MSGUNFMT_EXECUTABLE msgunfmt)
    if(MSGFMT_EXECUTABLE)
        set(_msgunfmt "")
        if(MSGUNFMT_EXECUTABLE)
            set(_msgunfmt ${MSGUNFMT_EXECUTABLE})
        endif()
        get_filename_component(_free_root ${WEILER_FREE_GAME_DATA} DIRECTORY)
        set(_core_po ${PROJECT_SOURCE_DIR}/third_party/rttr/data/RTTR/languages/rttr-de.po
                     ${PROJECT_SOURCE_DIR}/data/lang/weiler-de.po)
        add_test(NAME free_names
            COMMAND ${CMAKE_COMMAND} -DDATATOOL=$<TARGET_FILE:weiler-datatool>
                    -DNAMES=${PROJECT_SOURCE_DIR}/data/free/theme/names.tsv
                    -DPO=${PROJECT_SOURCE_DIR}/data/free/lang/spandorf-de.po
                    "-DCORE_PO=${_core_po}" -DFREE=${_free_root} -DWORK=${CMAKE_CURRENT_BINARY_DIR}/free_names
                    -DMSGFMT=${MSGFMT_EXECUTABLE} -DMSGUNFMT=${_msgunfmt}
                    -P ${CMAKE_CURRENT_SOURCE_DIR}/FreeNames.cmake)
    endif()
    # weiler-headless --free finds the free world ($WEILER_FREE_DATA) and plays its map
    add_test(NAME free_headless_option
        COMMAND ${CMAKE_COMMAND} -E env WEILER_FREE_DATA=${WEILER_FREE_GAME_DATA}
                $<TARGET_FILE:weiler-headless> --free --map ${_free_map} --ais 2 --minutes 2)
    set_tests_properties(free_headless_option PROPERTIES PASS_REGULAR_EXPRESSION "Simulated [0-9]+ GF")
    # Unit tests of the generators (palette, render toolkit, demo module: two runs byte-identical)
    get_property(_free_python GLOBAL PROPERTY WEILER_FREE_PYTHON)
    add_test(NAME free_py_tests
        COMMAND ${_free_python} -B -m unittest discover -s ${PROJECT_SOURCE_DIR}/tools/freedata/tests
                -t ${PROJECT_SOURCE_DIR}/tools/freedata)
endif()

# Interface scripts in the offscreen test mode (label "ui")
function(add_ui_test name size)
    cmake_parse_arguments(UI "FIRST_START" "SCRIPT" "" ${ARGN})
    if(NOT UI_SCRIPT)
        set(UI_SCRIPT ${name})
    endif()
    string(REPLACE ";" "|" args "${UI_UNPARSED_ARGUMENTS}")
    add_test(NAME ui_${name}
        COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_TEST_DATA}
                -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/${name} -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/${UI_SCRIPT}.txt
                -DSIZE=${size} -DFIRST_START=${UI_FIRST_START} "-DARGS=${args}"
                -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/RunScript.cmake)
    set_tests_properties(ui_${name} PROPERTIES LABELS ui)
endfunction()

set(_skirmish --map DATA/MAPS4/KARTE01.WLD --ais 1)
add_ui_test(tut 1080x2400 FIRST_START)
add_ui_test(sheets 1080x2400 ${_skirmish})
add_ui_test(misc 1080x2400 ${_skirmish})
add_ui_test(build 1080x2400 ${_skirmish})
add_ui_test(taps 1080x2400 ${_skirmish})
add_ui_test(save 1080x2400 ${_skirmish})
add_ui_test(camp 1080x2400)
add_ui_test(land 2400x1080)
add_ui_test(land_hd 1920x1080 SCRIPT land)
add_ui_test(attack 1080x2400 --map DATA/MAPS3/AKARTE01.WLD --ais 1 --warmup 60000 --autoplay)
add_ui_test(messages 1080x2400 --map DATA/MAPS3/AKARTE01.WLD --ais 1 --warmup 60000 --autoplay)
add_ui_test(goal 1080x2400 --map DATA/MAPS3/AKARTE01.WLD --ais 1 --warmup 60000 --autoplay --objective conquer)
add_ui_test(road 1080x2400 ${_skirmish})
add_ui_test(upgrade 1080x2400 ${_skirmish})
add_ui_test(road_land 2400x1080 SCRIPT road ${_skirmish})
add_ui_test(map 2400x1080 ${_skirmish})
add_ui_test(map_port 1080x2400 SCRIPT map ${_skirmish})
add_ui_test(grids 1080x2400 ${_skirmish})
add_ui_test(grids_land 2400x1080 SCRIPT grids ${_skirmish})
add_ui_test(names 1080x2400 --map DATA/MAPS4/KARTE01.WLD --ais 1 --warmup 36000 --autoplay)

# Game data missing: choosing a folder, remembering it, removable medium gone and back, lower case file names
add_test(NAME ui_datasetup
    COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DDATA=${WEILER_TEST_DATA}
            -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/datasetup -DSCRIPTS=${CMAKE_CURRENT_SOURCE_DIR}/ui
            -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/DataSetup.cmake)
set_tests_properties(ui_datasetup PROPERTIES LABELS ui)

# A game played over the interface is recorded and plays back the same with weiler-headless
add_test(NAME ui_record
    COMMAND ${CMAKE_COMMAND} -DWEILER=$<TARGET_FILE:weiler> -DHEADLESS=$<TARGET_FILE:weiler-headless>
            -DDATA=${WEILER_TEST_DATA} -DWORK=${CMAKE_CURRENT_BINARY_DIR}/ui/record
            -DSCRIPT=${CMAKE_CURRENT_SOURCE_DIR}/ui/record.txt -P ${CMAKE_CURRENT_SOURCE_DIR}/ui/RecordReplay.cmake)
set_tests_properties(ui_record PROPERTIES LABELS ui)

# Package builds (WEILER_SOURCE_PATHS=OFF): the programs find their data only next to themselves or in the install
# folder, which do not exist before installing. The tests get a program data folder in the build tree instead (links
# into the source and build tree, like the installed layout) through WEILER_APPDATA.
if(NOT WEILER_SOURCE_PATHS)
    set(_appdata ${CMAKE_CURRENT_BINARY_DIR}/appdata)
    file(MAKE_DIRECTORY ${_appdata})
    foreach(_link IN ITEMS "RTTR|${PROJECT_SOURCE_DIR}/third_party/rttr/data/RTTR" "fonts|${PROJECT_SOURCE_DIR}/data/fonts"
                          "music|${PROJECT_SOURCE_DIR}/data/music" "gamedata.list|${PROJECT_SOURCE_DIR}/data/gamedata.list"
                          "languages|${CMAKE_BINARY_DIR}/src/languages" "free|${CMAKE_BINARY_DIR}/freedata/free")
        string(REPLACE "|" ";" _link "${_link}")
        list(GET _link 0 _name)
        list(GET _link 1 _target)
        if(NOT EXISTS ${_appdata}/${_name} AND NOT IS_SYMLINK ${_appdata}/${_name})
            file(CREATE_LINK ${_target} ${_appdata}/${_name} SYMBOLIC)
        endif()
    endforeach()
    get_property(_tests DIRECTORY PROPERTY TESTS)
    set_property(TEST ${_tests} APPEND PROPERTY ENVIRONMENT "WEILER_APPDATA=${_appdata}")
endif()
