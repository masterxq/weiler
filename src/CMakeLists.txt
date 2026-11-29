# SPDX-License-Identifier: GPL-2.0-or-later

find_package(Boost 1.74 REQUIRED COMPONENTS program_options)

# Engine: game session on top of the RTTR core (no user interface)
add_library(weiler_engine STATIC
    engine/Campaign.cpp
    engine/DataPaths.cpp
    engine/ForeignEntryLog.cpp
    engine/Names.cpp
    engine/Session.cpp
)
target_include_directories(weiler_engine PUBLIC engine)
target_link_libraries(weiler_engine PUBLIC s25Main)
target_compile_features(weiler_engine PUBLIC cxx_std_20)
# Program data relative to the program (installed layout, also an unpacked package) and absolute
file(RELATIVE_PATH WEILER_APPDATA_REL "${CMAKE_INSTALL_PREFIX}/${WEILER_INSTALL_BINDIR}"
     "${CMAKE_INSTALL_PREFIX}/${WEILER_INSTALL_DATADIR}")
target_compile_definitions(weiler_engine PRIVATE
    WEILER_APPDATA_REL="${WEILER_APPDATA_REL}"
    WEILER_INSTALL_DATA_DIR="${CMAKE_INSTALL_PREFIX}/${WEILER_INSTALL_DATADIR}")
if(WEILER_SOURCE_PATHS)
    target_compile_definitions(weiler_engine PRIVATE
        WEILER_SOURCE_DATA_DIR="${PROJECT_SOURCE_DIR}/third_party/rttr/data"
        WEILER_FONT_DIR="${PROJECT_SOURCE_DIR}/data/fonts"
        WEILER_MUSIC_DIR="${PROJECT_SOURCE_DIR}/data/music"
        WEILER_LANG_DIR="${CMAKE_CURRENT_BINARY_DIR}/languages"
        WEILER_GAMEDATA_LIST="${PROJECT_SOURCE_DIR}/data/gamedata.list")
    if(WEILER_FREE_DATA)
        # Free game world in the build tree (data/free/CMakeLists.txt); installed it is <appData>/free
        target_compile_definitions(weiler_engine PRIVATE WEILER_FREE_DATA_DIR="${CMAKE_BINARY_DIR}/freedata/free")
    endif()
endif()

add_executable(weiler-headless tools/HeadlessMain.cpp)
target_link_libraries(weiler-headless PRIVATE weiler_engine Boost::program_options)

# Game application
find_package(SDL3 REQUIRED CONFIG)
find_package(PkgConfig REQUIRED)
pkg_check_modules(FREETYPE REQUIRED IMPORTED_TARGET freetype2)
pkg_check_modules(HARFBUZZ REQUIRED IMPORTED_TARGET harfbuzz)
pkg_check_modules(GLES REQUIRED IMPORTED_TARGET glesv2)
pkg_check_modules(VORBIS REQUIRED IMPORTED_TARGET vorbisfile vorbisenc vorbis ogg)

file(GLOB_RECURSE APP_SRC CONFIGURE_DEPENDS app/*.cpp app/*.h)
add_executable(weiler ${APP_SRC})
target_include_directories(weiler PRIVATE app)
target_link_libraries(weiler PRIVATE weiler_engine SDL3::SDL3 PkgConfig::FREETYPE PkgConfig::HARFBUZZ PkgConfig::GLES
    PkgConfig::VORBIS Boost::program_options)
# Written next to savegames (data set and version they were saved with)
target_compile_definitions(weiler PRIVATE WEILER_VERSION="${PROJECT_VERSION}")

# German texts of the core (post messages, mission texts) from the RTTR translation
# Weiler's own texts (informal address, mission texts) take precedence over the RTTR translation
find_program(MSGFMT_EXECUTABLE msgfmt)
find_program(MSGCAT_EXECUTABLE msgcat)
if(MSGFMT_EXECUTABLE AND MSGCAT_EXECUTABLE)
    set(WEILER_LANG_DIR ${CMAKE_CURRENT_BINARY_DIR}/languages)
    set(PO_FILE ${PROJECT_SOURCE_DIR}/third_party/rttr/data/RTTR/languages/rttr-de.po)
    set(WEILER_PO_FILE ${PROJECT_SOURCE_DIR}/data/lang/weiler-de.po)
    add_custom_command(OUTPUT ${WEILER_LANG_DIR}/rttr-de.mo
                       COMMAND ${CMAKE_COMMAND} -E make_directory ${WEILER_LANG_DIR}
                       COMMAND ${MSGCAT_EXECUTABLE} --use-first -o ${WEILER_LANG_DIR}/de.po ${WEILER_PO_FILE} ${PO_FILE}
                       COMMAND ${MSGFMT_EXECUTABLE} -o ${WEILER_LANG_DIR}/rttr-de.mo ${WEILER_LANG_DIR}/de.po
                       DEPENDS ${PO_FILE} ${WEILER_PO_FILE})
    add_custom_target(weiler_languages ALL DEPENDS ${WEILER_LANG_DIR}/rttr-de.mo)
    add_dependencies(weiler weiler_languages)
    install(FILES ${WEILER_LANG_DIR}/rttr-de.mo DESTINATION ${WEILER_INSTALL_DATADIR}/languages)
else()
    message(WARNING "msgfmt/msgcat (gettext) not found: messages of the core stay English")
endif()

install(TARGETS weiler RUNTIME DESTINATION ${WEILER_INSTALL_BINDIR})

# Tools for the free game world (inventory of the original structure, coverage check, packer); not installed
add_executable(weiler-datatool
    tools/datatool/BobWriter.cpp
    tools/datatool/Check.cpp
    tools/datatool/Compare.cpp
    tools/datatool/DatIdxWriter.cpp
    tools/datatool/Inventory.cpp
    tools/datatool/Json.cpp
    tools/datatool/MapWrite.cpp
    tools/datatool/NamesPo.cpp
    tools/datatool/Pack.cpp
    tools/datatool/RandomMap.cpp
    tools/datatool/Roles.cpp
    tools/datatool/SelfTest.cpp
    tools/datatool/main.cpp
)
target_link_libraries(weiler-datatool PRIVATE weiler_engine siedler2 Boost::program_options)
