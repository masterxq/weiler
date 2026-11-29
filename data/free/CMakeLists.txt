# SPDX-License-Identifier: GPL-2.0-or-later
# Free game world "Spandorf": generated at build time from tools/freedata (generators, GPL) and data/free
# (specifications, CC0), packed into the formats of the original by weiler-datatool. Nothing is checked in.
#   build/freedata/src        source tree written by tools/freedata/build.py (staging folders in src.cache)
#   build/freedata/maps       maps (layer folders of tools/freedata/mapgen.py, WLD files in out/)
#   build/freedata/free/S2    game data folder (DATA, GFX, FREEDATA.INI, free play maps), installed to <datadir>/free/S2
#   build/freedata/free/campaigns/<id>   campaign maps and missions (data/free/campaigns/<id>/*.lua)
#   build/freedata/free/theme/names.tsv, languages/rttr-de.mo   names of the free world (interface, core messages)

if(NOT WEILER_FREE_DATA)
    return()
endif()
find_package(Python3 COMPONENTS Interpreter)
set(_ok FALSE)
if(Python3_Interpreter_FOUND)
    execute_process(COMMAND ${Python3_EXECUTABLE} -c "import numpy, PIL" RESULT_VARIABLE _rc OUTPUT_QUIET ERROR_QUIET)
    if(_rc EQUAL 0)
        set(_ok TRUE)
    endif()
endif()
if(NOT _ok)
    message(WARNING "python3 with numpy and PIL (Debian: python3-numpy, python3-pil) not found: "
                    "the free game world is not built")
    return()
endif()

set(FREE_BUILD ${CMAKE_BINARY_DIR}/freedata)
set(FREE_OUT ${FREE_BUILD}/free)
set(FREE_REF ${CMAKE_CURRENT_SOURCE_DIR}/reference)
set(FREE_RTTR ${PROJECT_SOURCE_DIR}/third_party/rttr/data/RTTR)
set(FREE_TOOLS ${PROJECT_SOURCE_DIR}/tools/freedata)
cmake_host_system_information(RESULT _cores QUERY NUMBER_OF_LOGICAL_CORES)
file(GLOB_RECURSE _generators CONFIGURE_DEPENDS ${FREE_TOOLS}/*.py)
# The map tools, the unit tests and the contact sheet tool are no input of the graphics
list(FILTER _generators EXCLUDE REGEX "/mapkit/|/tests/|/mapgen\\.py$|/mappreview\\.py$|/sheet\\.py$")
file(GLOB_RECURSE _world CONFIGURE_DEPENDS ${FREE_RTTR}/gamedata/world/*.lua)

# 1. Copy rules of the role map expanded to index pairs (indices filled by copies are not generated)
add_custom_command(OUTPUT ${FREE_BUILD}/copies.json
    COMMAND ${CMAKE_COMMAND} -E make_directory ${FREE_BUILD}
    COMMAND weiler-datatool copies --inventory ${FREE_REF}/inventory.json --roles ${FREE_REF}/roles.json
            -o ${FREE_BUILD}/copies.json.new
    COMMAND ${CMAKE_COMMAND} -E copy_if_different ${FREE_BUILD}/copies.json.new ${FREE_BUILD}/copies.json
    DEPENDS weiler-datatool ${FREE_REF}/inventory.json ${FREE_REF}/roles.json
    COMMENT "Free game world: copy rules")

# 2. Source tree (incremental: only jobs whose code or input changed run again)
add_custom_command(OUTPUT ${FREE_BUILD}/src.stamp
    COMMAND ${Python3_EXECUTABLE} -B ${FREE_TOOLS}/build.py --inventory ${FREE_REF}/inventory.json
            --roles ${FREE_REF}/roles.json --copies ${FREE_BUILD}/copies.json --rttr ${FREE_RTTR}
            --ini ${CMAKE_CURRENT_SOURCE_DIR}/FREEDATA.INI --out ${FREE_BUILD}/src -j ${_cores}
            --stamp ${FREE_BUILD}/src.stamp
    DEPENDS ${_generators} ${_world} ${FREE_RTTR}/sound.scs ${FREE_REF}/inventory.json ${FREE_REF}/roles.json
            ${FREE_BUILD}/copies.json ${CMAKE_CURRENT_SOURCE_DIR}/FREEDATA.INI
    COMMENT "Free game world: generating the source tree")

# 3. Maps from their descriptions (data/free/maps/*.json, tools/freedata/mapgen.py, weiler-datatool map)
file(GLOB _map_specs CONFIGURE_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/maps/*.json)
file(GLOB _map_tools CONFIGURE_DEPENDS ${FREE_TOOLS}/mapkit/*.py)
add_custom_command(OUTPUT ${FREE_BUILD}/maps.stamp
    COMMAND ${CMAKE_COMMAND} -DPYTHON=${Python3_EXECUTABLE} -DDATATOOL=$<TARGET_FILE:weiler-datatool>
            -DTOOLS=${FREE_TOOLS} -DSPECDIR=${CMAKE_CURRENT_SOURCE_DIR}/maps -DRTTR=${FREE_RTTR}
            -DWORK=${FREE_BUILD}/maps -DSTAMP=${FREE_BUILD}/maps.stamp
            -P ${CMAKE_CURRENT_SOURCE_DIR}/BuildFreeMaps.cmake
    DEPENDS weiler-datatool ${_map_specs} ${_map_tools} ${FREE_TOOLS}/mapgen.py
            ${CMAKE_CURRENT_SOURCE_DIR}/BuildFreeMaps.cmake
    COMMENT "Free game world: maps")

# 4. Pack, copy the maps, check (data/free/BuildFreeData.cmake); the build fails if the check finds errors
add_custom_command(OUTPUT ${FREE_BUILD}/S2.stamp
    COMMAND ${CMAKE_COMMAND} -DDATATOOL=$<TARGET_FILE:weiler-datatool> -DSRC=${FREE_BUILD}/src -DOUT=${FREE_OUT}
            -DREF=${FREE_REF} -DRTTR=${FREE_RTTR} -DDOCS=${CMAKE_CURRENT_SOURCE_DIR} -DMAPS=${FREE_BUILD}/maps/out
            -DSTAMP=${FREE_BUILD}/S2.stamp -P ${CMAKE_CURRENT_SOURCE_DIR}/BuildFreeData.cmake
    DEPENDS weiler-datatool ${FREE_BUILD}/src.stamp ${FREE_BUILD}/maps.stamp
            ${CMAKE_CURRENT_SOURCE_DIR}/BuildFreeData.cmake ${CMAKE_CURRENT_SOURCE_DIR}/LICENSE
            ${CMAKE_CURRENT_SOURCE_DIR}/README.md
    COMMENT "Free game world: packing, maps, check")

# 5. Names of the free world: checked (the build fails on missing names), installed for the interface
#    (free/theme/names.tsv, read by src/engine/Names.cpp) and written as translation of the core names
set(FREE_NAMES ${CMAKE_CURRENT_SOURCE_DIR}/theme/names.tsv)
add_custom_command(OUTPUT ${FREE_OUT}/theme/names.tsv ${FREE_BUILD}/lang/names-de.po
    COMMAND weiler-datatool names ${FREE_NAMES} --po ${FREE_BUILD}/lang/names-de.po
    COMMAND ${CMAKE_COMMAND} -E copy ${FREE_NAMES} ${FREE_OUT}/theme/names.tsv
    DEPENDS weiler-datatool ${FREE_NAMES}
    COMMENT "Free game world: names")
set(_free_outputs ${FREE_BUILD}/S2.stamp ${FREE_OUT}/theme/names.tsv)

# 6. Messages of the core with the names of the free world (free/languages/rttr-de.mo, bound by Weiler in the free
#    world): own messages, the generated names, then Weiler's and RTTR's translation (first entry wins)
find_program(MSGFMT_EXECUTABLE msgfmt)
find_program(MSGCAT_EXECUTABLE msgcat)
if(MSGFMT_EXECUTABLE AND MSGCAT_EXECUTABLE)
    set(_po_free ${CMAKE_CURRENT_SOURCE_DIR}/lang/spandorf-de.po)
    set(_po_weiler ${PROJECT_SOURCE_DIR}/data/lang/weiler-de.po)
    set(_po_rttr ${FREE_RTTR}/languages/rttr-de.po)
    add_custom_command(OUTPUT ${FREE_OUT}/languages/rttr-de.mo
        COMMAND ${MSGFMT_EXECUTABLE} -c -o /dev/null ${_po_free}
        COMMAND ${MSGFMT_EXECUTABLE} -c -o /dev/null ${FREE_BUILD}/lang/names-de.po
        COMMAND ${MSGCAT_EXECUTABLE} --use-first -o ${FREE_BUILD}/lang/de.po ${_po_free}
                ${FREE_BUILD}/lang/names-de.po ${_po_weiler} ${_po_rttr}
        COMMAND ${CMAKE_COMMAND} -E make_directory ${FREE_OUT}/languages
        COMMAND ${MSGFMT_EXECUTABLE} -o ${FREE_OUT}/languages/rttr-de.mo ${FREE_BUILD}/lang/de.po
        DEPENDS ${_po_free} ${FREE_BUILD}/lang/names-de.po ${_po_weiler} ${_po_rttr}
        COMMENT "Free game world: translations")
    list(APPEND _free_outputs ${FREE_OUT}/languages/rttr-de.mo)
else()
    message(WARNING "msgfmt/msgcat (gettext) not found: the free world shows the core messages with the names of the "
                    "original data")
endif()
# 7. Campaigns of the free world (data/free/campaigns/<id>/*.lua next to the maps of step 3/4)
file(GLOB_RECURSE _campaign_files CONFIGURE_DEPENDS RELATIVE ${CMAKE_CURRENT_SOURCE_DIR}/campaigns
     ${CMAKE_CURRENT_SOURCE_DIR}/campaigns/*.lua)
foreach(_f IN LISTS _campaign_files)
    add_custom_command(OUTPUT ${FREE_OUT}/campaigns/${_f}
        COMMAND ${CMAKE_COMMAND} -E copy ${CMAKE_CURRENT_SOURCE_DIR}/campaigns/${_f} ${FREE_OUT}/campaigns/${_f}
        DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/campaigns/${_f}
        COMMENT "Free game world: campaign ${_f}")
    list(APPEND _free_outputs ${FREE_OUT}/campaigns/${_f})
endforeach()
add_custom_target(weiler_free_data ALL DEPENDS ${_free_outputs})

# For the tests (tests/CMakeLists.txt): game data folder of the free world
set_property(GLOBAL PROPERTY WEILER_FREE_GAME_DATA ${FREE_OUT}/S2)
set_property(GLOBAL PROPERTY WEILER_FREE_PYTHON ${Python3_EXECUTABLE})

install(DIRECTORY ${FREE_OUT}/ DESTINATION ${WEILER_INSTALL_DATADIR}/free)
