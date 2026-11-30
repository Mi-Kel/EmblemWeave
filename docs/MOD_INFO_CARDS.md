# Mod information cards

Hovering an installed mod (or focusing its row with the keyboard) shows a small
card after a short delay. The card is informational: clicking the mod, its
toggle and its buttons still work as before.

## Where the information comes from

GameBanana installs already record the mod ID, page URL and name in
`emblemweave.json`. When a card opens, the launcher asks GameBanana API v11 for
that page's `_sName`, `_sText`, `_sVersion`, `_sProfileUrl`, `_aSubmitter` and
`_aPreviewMedia` in one request. HTML in `_sText` is reduced to plain text.
Thumbnails prefer the 530 px preview and are fetched only from GameBanana image
hosts.

The response is cached in `<config dir>/mod-info-cache.json`. A stale entry is
shown immediately and refreshed once per launcher session; a failed refresh
keeps the previous cached values, and a card never waits on the network before
showing the name and page link it already has. The cache is launcher-owned; the
game runtime and NXP plugins do not use this network path.

Bundled and manual mods do not have a GameBanana page. They show a neutral
source line and only the metadata the launcher actually has. Trinity Core is a
bundled first-party component and gets a dedicated card: the official
`assets/brand/trinity.png`, the name Trinity Core, author XiØN, the description
"A unified code-mod plugin for EmblemWeave, fefw-recomp, and ObeliskChamber."
and a link to https://github.com/XiONDiGiTaL. It is not presented as a
GameBanana download.

## Interaction

- The card appears after roughly 320 ms of hover and stays while the pointer
  moves into it.
- A short grace period avoids flicker when moving between neighbouring rows.
- It is clamped to the launcher window, so it does not open off-screen.
- Descriptions are truncated to 420 characters; a cut ends with an ellipsis
  rather than in the middle of a word, so long text never grows without bound.
- Rows remain selectable and the card does not take focus.

The keyboard path uses the same row hover/focus state. The launcher has no
controller cursor for this surface; the card is additive information, not a
required step for mod management.

## Tests and limits

`mods::tests::gamebanana_page_details_become_a_readable_card` covers the API
field mapping, HTML reduction, author link and 530 px image choice. The cache
is best-effort; a deleted page or an offline network leaves the last known
values in place. A stale cache entry was shown for a page id GameBanana does not
serve, so the fallback is exercised by the same run.

The layout has been checked in `--screenshot` runs at 1440x900 and 1120x720: a
420-character description, a long title crossing the window's right edge (the
card moves under the title when neither side has room), the Trinity card near
the bottom of a 720-high window (kept fully on screen by its measured height),
and the pointer moving from the title into the card. The timings are unit
tested (`the_card_waits_before_showing_and_leaves_after_its_grace`), as is the
keyboard path (`the_card_lets_go_when_keyboard_focus_leaves_the_title`).
