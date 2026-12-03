// SPDX-License-Identifier: GPL-3.0-or-later
// Service stubs on POSIX platforms, each an explicit absence rather than a silent gap. logfault is not one of them: it is portable
// and builds from src/services/logfault.cpp on every platform.
//
//   * modapi file edits (src/services/mods_dll.cpp): loading code mods means LoadLibrary on an exefs/*.dll and a guest-table ABI.
//     On Linux no mod is loaded, so no edit is registered: file_edit_wanted answers false and file_edit_run false, which lets the
//     RomFS image build without the per-file lookup.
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
#include "nxrt/mod_panels.h"
#include "nxrt/services_api.h"
#include "services_internal.h"

namespace nxrt::services {

namespace modapi {

bool file_edit_wanted(const std::string&) { return false; }
bool file_edit_run(const std::string&, std::vector<uint8_t>&) { return false; }
bool file_edits_close() { return false; }

// Code mods are Windows DLLs loaded into the guest ABI. A native Linux build has no loader for them yet, so the menu shows no
// mod panels, no notice, and the game module's built-in graphics edits cannot be registered. site_in_build answers true because
// no site list is known: the game module then leaves every hook site alone.
bool site_list_known() { return false; }
bool site_in_build(uint64_t, const char*, uint64_t) { return true; }
int sites_missing(const std::string&) { return -1; }
std::string notice() { return {}; }
void set_codec(const ModCodec&) {}
bool add_runtime_edit(const char*, bool (*)(const std::string&), void (*)(const NxModFile*, void*), void*) { return false; }
void load_dll_mods(uint64_t, uint64_t) {}
std::vector<PanelInfo> panels() { return {}; }
void set_panel_visible(bool) {}

}  // namespace modapi

}  // namespace nxrt::services

namespace nxrt::audio {

std::shared_ptr<AudioSink> make_xaudio2_sink() { return nullptr; }
std::wstring default_output_id() { return std::wstring(); }
std::vector<OutputDevice> list_output_devices() { return {}; }

}  // namespace nxrt::audio

#endif  // !_WIN32
