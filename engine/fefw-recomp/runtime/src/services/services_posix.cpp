// SPDX-License-Identifier: GPL-3.0-or-later
// Service stubs on POSIX platforms, each an explicit absence rather than a silent gap.
//
//   * logfault (src/services/logfault.cpp): the "lm" service's fatal/error hooks are a Windows log-file facility. Registering it
//     does nothing, resetting does nothing, and the destination mask reads 0 (no channel). Nothing in the runtime reads it on a
//     successful run; the test that asserts its default is Windows-only.
//   * modapi file edits (src/services/mods_dll.cpp): loading code mods means LoadLibrary on an exefs/*.dll and a guest-table ABI.
//     On Linux no mod is loaded, so no edit is registered: file_edit_wanted answers false and file_edit_run false, which lets the
//     RomFS image build without the per-file lookup.
//   * the screenshot app (src/services/album.cpp): it decodes the guest's JPEG into a Windows bitmap and writes it through the
//     Windows album folder. There is no POSIX album path, so make_screenshot_app returns null and the service is simply not
//     installed (the game's screenshot call then reports "not available").
//   * the audio sink (src/services/audio_xaudio2.cpp): XAudio2 is Windows-only. make_xaudio2_sink returns null and
//     default_output_id returns "", so the audio service reports no output device instead of opening one.
//
// docs/LINUX.md lists these with the other absent services.
#ifndef _WIN32

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "nxrt/audio_sink.h"
#include "nxrt/services_api.h"
#include "services_internal.h"

namespace nxrt::services {

void register_logfault() {}
void logfault_reset() {}
uint32_t logfault_destination() { return 0; }

std::shared_ptr<ipc::Service> make_screenshot_app() { return nullptr; }

namespace modapi {

bool file_edit_wanted(const std::string&) { return false; }
bool file_edit_run(const std::string&, std::vector<uint8_t>&) { return false; }
bool file_edits_close() { return false; }

}  // namespace modapi

}  // namespace nxrt::services

namespace nxrt::audio {

std::shared_ptr<AudioSink> make_xaudio2_sink() { return nullptr; }
std::wstring default_output_id() { return std::wstring(); }

}  // namespace nxrt::audio

#endif  // !_WIN32
