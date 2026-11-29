# SPDX-License-Identifier: GPL-2.0-or-later
cmake_minimum_required(VERSION 3.25)
if(POLICY CMP0167)
    cmake_policy(SET CMP0167 NEW)
endif()
project(weiler VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE RelWithDebInfo CACHE STRING "" FORCE)
endif()

option(WEILER_USE_CCACHE "Use ccache if available" ON)
set(WEILER_CCACHE_DIR "" CACHE PATH "Cache directory for ccache (default: <build>/ccache)")
find_program(CCACHE_PROGRAM ccache)
if(WEILER_USE_CCACHE AND CCACHE_PROGRAM)
    if(NOT WEILER_CCACHE_DIR)
        set(WEILER_CCACHE_DIR ${CMAKE_BINARY_DIR}/ccache)
    endif()
    set(_launcher ${CMAKE_COMMAND} -E env CCACHE_DIR=${WEILER_CCACHE_DIR} ${CCACHE_PROGRAM})
    set(CMAKE_C_COMPILER_LAUNCHER ${_launcher})
    set(CMAKE_CXX_COMPILER_LAUNCHER ${_launcher})
endif()

# Target CPU on arm64: the phone has Cortex-A76 + Cortex-A55 (ARMv8.2-A). The flags are only used when the compiler
# accepts them; WEILER_ARM_TUNING=OFF keeps the generic ARMv8-A code (any arm64 device).
if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64|ARM64)$")
    option(WEILER_ARM_TUNING "Optimize for ARMv8.2-A (Cortex-A76/A55)" ON)
    if(WEILER_ARM_TUNING)
        include(CheckCXXCompilerFlag)
        set(_arm_candidates "-march=armv8.2-a+fp16+dotprod -mtune=cortex-a76.cortex-a55" "-march=armv8.2-a -mtune=cortex-a76"
                            "-march=armv8.2-a")
        foreach(_flags IN LISTS _arm_candidates)
            string(MAKE_C_IDENTIFIER "WEILER_ARM_${_flags}" _var)
            set(CMAKE_REQUIRED_FLAGS "${_flags}")
            check_cxx_compiler_flag("" ${_var})
            unset(CMAKE_REQUIRED_FLAGS)
            if(${_var})
                separate_arguments(_list UNIX_COMMAND "${_flags}")
                add_compile_options(${_list})
                message(STATUS "arm64 tuning: ${_flags}")
                break()
            endif()
        endforeach()
    endif()
endif()

include(GNUInstallDirs)
# Install layout. Debian: -DWEILER_INSTALL_BINDIR=games -DWEILER_INSTALL_DATADIR=share/games/weiler
set(WEILER_INSTALL_BINDIR "${CMAKE_INSTALL_BINDIR}" CACHE STRING "Folder of the programs, relative to the prefix")
set(WEILER_INSTALL_DATADIR "${CMAKE_INSTALL_DATADIR}/weiler" CACHE STRING
    "Folder of the program data (fonts, music, RTTR data), relative to the prefix")
# Development builds find the program data in the source and build tree. Packages turn this off, the installed
# program then contains no path of the build machine and finds its data next to itself.
option(WEILER_SOURCE_PATHS "Find the program data in the source and build tree (development builds)" ON)
# Free game world "Spandorf" (tools/freedata, data/free): generated at build time, needs python3 with numpy and PIL
option(WEILER_FREE_DATA "Build and install the free game world (generated, replaces the data of the Gold Edition)" ON)

include(CTest)

add_subdirectory(third_party/rttr)
add_subdirectory(src)
add_subdirectory(data)
if(BUILD_TESTING)
    add_subdirectory(tests)
endif()
