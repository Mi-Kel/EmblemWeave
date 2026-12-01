// SPDX-License-Identifier: GPL-3.0-or-later
#include "test_framework.h"

#include <cmath>
#include <string>

#include "nxrt/ui_theme.h"

NXTEST_GROUP(gfx_ui_theme)

namespace {

bool same(const ImVec4& a, const ImVec4& b) {
    return std::fabs(a.x - b.x) < 1e-6f && std::fabs(a.y - b.y) < 1e-6f && std::fabs(a.z - b.z) < 1e-6f &&
           std::fabs(a.w - b.w) < 1e-6f;
}

}  // namespace

NXTEST(schemes_change_surfaces_and_accents) {
    nxrt::ui_theme::apply_palette(nxrt::ui_theme::Palette::Xion, -1);
    const ImVec4 xion_bg = nxrt::ui_theme::bg;
    const ImVec4 xion_accent = nxrt::ui_theme::accent;
    CHECK(nxrt::ui_theme::palette() == nxrt::ui_theme::Palette::Xion);
    CHECK(nxrt::ui_theme::hue() == -1);

    nxrt::ui_theme::apply_palette(nxrt::ui_theme::Palette::Frost, -1);
    CHECK(nxrt::ui_theme::palette() == nxrt::ui_theme::Palette::Frost);
    CHECK(!same(xion_bg, nxrt::ui_theme::bg));
    CHECK(!same(xion_accent, nxrt::ui_theme::accent));
    CHECK(nxrt::ui_theme::ink.x > 0.8f);   // Frost's text stays light on its dark surfaces

    nxrt::ui_theme::apply_palette(nxrt::ui_theme::Palette::Xion, -1);
    CHECK(same(xion_bg, nxrt::ui_theme::bg));
    CHECK(same(xion_accent, nxrt::ui_theme::accent));
}

NXTEST(custom_hue_changes_only_the_accent_family) {
    nxrt::ui_theme::apply_palette(nxrt::ui_theme::Palette::Ember, -1);
    const ImVec4 bg = nxrt::ui_theme::bg;
    const ImVec4 panel = nxrt::ui_theme::panel;
    const ImVec4 ink = nxrt::ui_theme::ink;
    const ImVec4 body = nxrt::ui_theme::body;
    const ImVec4 muted = nxrt::ui_theme::muted;

    nxrt::ui_theme::apply_palette(nxrt::ui_theme::Palette::Ember, 210);
    CHECK(nxrt::ui_theme::hue() == 210);
    CHECK(same(bg, nxrt::ui_theme::bg));
    CHECK(same(panel, nxrt::ui_theme::panel));
    CHECK(same(ink, nxrt::ui_theme::ink));
    CHECK(same(body, nxrt::ui_theme::body));
    CHECK(same(muted, nxrt::ui_theme::muted));
    CHECK(nxrt::ui_theme::accent.z > nxrt::ui_theme::accent.x);   // blue-shifted accent
    CHECK(nxrt::ui_theme::accent_soft.w < 0.2f);
}

NXTEST(hue_validation_falls_back_to_the_scheme) {
    nxrt::ui_theme::apply_palette(nxrt::ui_theme::Palette::Verdant, 400);
    CHECK(nxrt::ui_theme::hue() == -1);
    CHECK(nxrt::ui_theme::accent.y > nxrt::ui_theme::accent.x);   // Verdant's green

    nxrt::ui_theme::apply_palette(nxrt::ui_theme::Palette::Verdant, -7);
    CHECK(nxrt::ui_theme::hue() == -1);
    CHECK(!nxrt::ui_theme::valid_hue(360));
    CHECK(nxrt::ui_theme::valid_hue(0));
    CHECK(nxrt::ui_theme::valid_hue(359));
}

NXTEST(palette_names_are_stable_and_case_insensitive) {
    CHECK(nxrt::ui_theme::palette_from_name("xion") == nxrt::ui_theme::Palette::Xion);
    CHECK(nxrt::ui_theme::palette_from_name("ARCADE") == nxrt::ui_theme::Palette::Arcade);
    CHECK(nxrt::ui_theme::palette_from_name("Fe") == nxrt::ui_theme::Palette::Fe);
    CHECK(nxrt::ui_theme::palette_from_name("ember") == nxrt::ui_theme::Palette::Ember);
    CHECK(nxrt::ui_theme::palette_from_name("verdant") == nxrt::ui_theme::Palette::Verdant);
    CHECK(nxrt::ui_theme::palette_from_name("frost") == nxrt::ui_theme::Palette::Frost);
    CHECK(nxrt::ui_theme::palette_from_name("not-a-scheme") == nxrt::ui_theme::Palette::Xion);
    CHECK(std::string(nxrt::ui_theme::palette_name(nxrt::ui_theme::Palette::Xion)) == "XiØN");
}
