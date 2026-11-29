// SPDX-License-Identifier: GPL-3.0-or-later
// The HDR half of nxrt::extras on POSIX platforms: absent, because there is no swapchain.
//
// hdr_note_layer_luminance() is the game's declaration of the layer's luminance range (HdrMode::Native). It refreshes the paper
// white/peak levels and the swapchain metadata kept by the Vulkan device (src/gfx). A Linux build has no graphics half, so the
// call records nothing and logs nothing; the value would have nowhere to go.
//
// Declared here rather than by including nxrt/extras.h, whose other entries describe renderer state this build does not have.
#ifndef _WIN32

namespace nxrt::extras {

void hdr_note_layer_luminance(bool /*extended*/, unsigned /*min_nits*/, unsigned /*max_nits*/) {}

}  // namespace nxrt::extras

#endif  // !_WIN32
