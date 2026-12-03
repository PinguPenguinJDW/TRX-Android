cmake_minimum_required(VERSION 3.22)
project(TRXAndroid LANGUAGES C CXX)

get_filename_component(ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(SDL_SHARED ON CACHE BOOL "")
set(SDL_STATIC OFF CACHE BOOL "")
set(SDL_TEST_LIBRARY OFF CACHE BOOL "")
set(SDL_TEST OFF CACHE BOOL "")
set(SDL_HIDAPI_LIBUSB OFF CACHE BOOL "")
add_subdirectory("${DEPS}/SDL-release-2.32.10" sdl EXCLUDE_FROM_ALL)
set(PCRE2_BUILD_PCRE2GREP OFF CACHE BOOL "")
set(PCRE2_BUILD_TESTS OFF CACHE BOOL "")
set(PCRE2_STATIC_PIC ON CACHE BOOL "")
add_subdirectory("${DEPS}/pcre2-pcre2-10.45" pcre EXCLUDE_FROM_ALL)

set(lua_dir "${DEPS}/lua-5.4.8/src")
file(GLOB lua_sources "${lua_dir}/*.c")
list(REMOVE_ITEM lua_sources "${lua_dir}/lua.c" "${lua_dir}/luac.c")
add_library(lua STATIC ${lua_sources})
target_include_directories(lua PUBLIC "${lua_dir}")
target_compile_definitions(lua PRIVATE LUA_USE_POSIX)

include("${CMAKE_BINARY_DIR}/sources.cmake")
add_library(main SHARED ${TRX_SOURCES}
    "${ROOT}/src/trx/gl/es.c"
    "${ROOT}/src/trx/core/log_unknown.c"
    "${CMAKE_BINARY_DIR}/trx_embedded_lua.c"
    "${CMAKE_BINARY_DIR}/trx_init.c")
target_compile_options(main PRIVATE -std=gnu2x -fms-extensions -Wno-microsoft-anon-tag)
target_compile_definitions(main PRIVATE DEBUG=0 MESON_BUILD PCRE2_CODE_UNIT_WIDTH=8)
target_include_directories(main PRIVATE "${CMAKE_CURRENT_LIST_DIR}/include" "${ROOT}/src" "${DEPS}/uthash-2.3.0/src"
    "${DEPS}/ffmpeg-8.1.2" "${CMAKE_BINARY_DIR}/include")
target_link_libraries(main PRIVATE SDL2::SDL2 lua pcre2-8 GLESv3 android log z m)
foreach(lib IN ITEMS avfilter avformat avcodec swscale swresample avutil)
    add_library(${lib} SHARED IMPORTED)
    set_target_properties(${lib} PROPERTIES IMPORTED_LOCATION "${DEPS}/lib/arm64-v8a/lib${lib}.so")
    target_link_libraries(main PRIVATE ${lib})
endforeach()
