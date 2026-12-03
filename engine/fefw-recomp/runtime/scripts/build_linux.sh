#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Native Linux build of the portable nxrt runtime.
#
# This builds the full runtime base, the link/start smoke test and (by default)
# the Windows-independent test suite. It does NOT build a game executable: the
# graphics shell and lifted game modules are still missing. The SDL3 audio sink
# is built and its no-server fallback is covered by the tests.
# See docs/LINUX.md and docs/LINUX_PORT_STATUS.md.
#
# Usage:
#   scripts/build_linux.sh [--build-dir DIR] [--build-type Release|Debug]
#                         [--no-tests] [--clean] [--help]
#
# Environment:
#   CC, CXX       compilers (default: clang/clang++, then gcc/g++)
#   JOBS          parallel build jobs (default: online CPUs)
#   BUILD_DIR     same as --build-dir
#   BUILD_TYPE    same as --build-type

set -eu

here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/.." && pwd)
build_dir=${BUILD_DIR:-"$root/build/linux-native"}
build_type=${BUILD_TYPE:-Release}
run_tests=1
clean=0

usage() {
    cat <<'EOF'
Native Linux build of the portable nxrt runtime.

Usage: scripts/build_linux.sh [--build-dir DIR] [--build-type Release|Debug]
                              [--tests|--no-tests] [--clean] [--help]

Environment: CC, CXX, JOBS, BUILD_DIR, BUILD_TYPE
EOF
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --build-dir) build_dir=${2:?--build-dir needs a directory}; shift 2 ;;
        --build-type) build_type=${2:?--build-type needs a value}; shift 2 ;;
        --tests) run_tests=1; shift ;;
        --no-tests) run_tests=0; shift ;;
        --clean) clean=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) echo "build_linux.sh: unknown argument $1" >&2; usage >&2; exit 2 ;;
    esac
done

if [ -z "${CC:-}" ] || [ -z "${CXX:-}" ]; then
    if command -v clang >/dev/null 2>&1 && command -v clang++ >/dev/null 2>&1; then
        CC=${CC:-clang}
        CXX=${CXX:-clang++}
    elif command -v gcc >/dev/null 2>&1 && command -v g++ >/dev/null 2>&1; then
        CC=${CC:-gcc}
        CXX=${CXX:-g++}
    else
        echo "build_linux.sh: install clang/clang++ (preferred) or gcc/g++" >&2
        exit 1
    fi
fi

for tool in cmake ninja "$CC" "$CXX"; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "build_linux.sh: '$tool' is not on PATH" >&2
        exit 1
    fi
done

if [ -z "${JOBS:-}" ]; then
    JOBS=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 4)
fi

if [ "$clean" -eq 1 ]; then
    rm -rf "$build_dir"
fi
mkdir -p "$build_dir"

echo "== native Linux runtime build =="
echo "root:       $root"
echo "build:      $build_dir"
echo "compilers:  $CC / $CXX"
echo "build type: $build_type"
echo "jobs:       $JOBS"
echo "tests:      $run_tests"
echo

cmake -S "$root" -B "$build_dir" -G Ninja \
    -DCMAKE_BUILD_TYPE="$build_type" \
    -DCMAKE_C_COMPILER="$CC" \
    -DCMAKE_CXX_COMPILER="$CXX" \
    -DNXRT_PLATFORM_ONLY=OFF \
    -DNXRT_BUILD_GFX=OFF \
    -DNXRT_BUILD_TESTS="$([ "$run_tests" -eq 1 ] && echo ON || echo OFF)" \
    -DNXRT_DAV1D=OFF \
    -DNXRT_LIBVPX=OFF

cmake --build "$build_dir" --target nxrt_linux_link_check -j "$JOBS"
"$build_dir/nxrt_linux_link_check"

if [ "$run_tests" -eq 1 ]; then
    cmake --build "$build_dir" --target nxrt_platform_selftest nxrt_tests -j "$JOBS"
    ctest --test-dir "$build_dir" --output-on-failure
fi

cat <<'EOF'

Native runtime base: built and started (SDL3 audio sink included).
Not produced by this script: nxrt_gfx, the lifted game modules or a playable
game executable. docs/LINUX.md lists those remaining milestones; do not label
this output a native game build.
EOF
