// SPDX-License-Identifier: GPL-3.0-or-later
// The movie stack on POSIX platforms, cut down to what a Linux build can offer.
//
// src/media/movie_ffmpeg.cpp loads a Windows avcodec/avutil DLL pair at run time and its hardware path is D3D11VA, so the whole
// backend is Windows-only. src/media/movie_mf.cpp is Media Foundation (Switch 1 movies). The Switch 2 movie decoder
// (movie_vdec.cpp) still builds on Linux; these are the answers it gets:
//
//   * ffmpeg::available()      false, so every movie falls back to dav1d or to the "no decoder" path;
//   * ffmpeg::version()        "" (nothing was loaded);
//   * ffmpeg::open()           nullptr (no decoder object exists);
//   * close/decode/drain       no-ops, reachable only with a decoder open() never returned;
//   * hardware()               false;
//   * install_movie_hle()      false: the movie services are not installed, so the game's movie calls report "not available";
//   * nvn::be::gpu fence       last_serial() 0 and serial_done() true: there is no GPU half on this build, so a freed movie frame is
//                              released immediately instead of waiting for a serial that will never be signalled;
//   * dav1d_nxrt_thread_hook   the pointer the Windows dav1d backend declares (third_party/dav1d/src/win32/thread.c). The POSIX
//                              backend has no thread hook, so it stays null and movie_vdec's assignment has no effect.
//
// docs/LINUX.md lists this with the other absent subsystems: no video playback on Linux yet.
#ifndef _WIN32

#include <cstddef>
#include <cstdint>
#include <vector>

#include "movie_ffmpeg.h"
#include "nxrt/movie.h"

extern "C" void (*dav1d_nxrt_thread_hook)(int) = nullptr;

namespace nxrt::nvn::be::gpu {

#ifndef NXRT_HAS_GFX
// The graphics shell (nvn_gpu.cpp) owns these when it is part of the build.
uint64_t last_serial() { return 0; }
bool serial_done(uint64_t) { return true; }
#endif

}  // namespace nxrt::nvn::be::gpu

namespace nxrt::media {

bool install_movie_hle() { return false; }

namespace ffmpeg {

bool available() { return false; }
const char* version() { return ""; }
Decoder* open(const std::vector<uint8_t>&, int, bool) { return nullptr; }
bool hardware(const Decoder*) { return false; }
void close(Decoder*) {}
void decode(Decoder*, const uint8_t*, size_t, int64_t, std::vector<Frame>&) {}
void drain(Decoder*, std::vector<Frame>&) {}

}  // namespace ffmpeg

}  // namespace nxrt::media

#endif  // !_WIN32
