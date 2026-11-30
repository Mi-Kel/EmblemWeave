# GameBanana main-menu investigation

Status: 30 November 2026. This is an investigation, not a shipped feature. The
menu text and confirmation are replaceable, but the browser action is not
reachable from a Trinity code mod with the interfaces this runtime exposes.
Shipping only one half would leave a menu that says one thing and behaves
another; that was rejected.

## What the menu actually is

The main-menu DLC entry is game text, not an executable string. It comes from
the compressed message table:

```text
romfs/Msg/<language>/System.msbt.zst
```

The English (USen) file inspected in this workspace is 47,502 bytes, SHA-256
`79c641514805d373424ab68123e1955b046d769b44ba4f3cb12dfd21707327e6`. The
labels and values are:

| Label | USen value |
| --- | --- |
| `MID_Title_eShop` | `DLC` |
| `MID_Title_eShop_Help` | `This will take you to Nintendo eShop, where you can view DLC (downloadable content).` |
| `MID_Title_eShop_Help_Confirm` | `Do you want to open Nintendo eShop?` |
| `MID_Title_eShop_Restart_Message` | `Once your download is complete, close and then restart Fire Emblem: Fortune's Weave to access the purchased DLC.` |

The same labels exist in `EUen`, all the European languages, `JPja`, `KRko`,
`CNzh` and `TWzh`. The localized values are in those files; a text replacement
must update each language independently if the entry is not to fall back to
English.

The entry's position, styling and navigation are not separate resources: the
message is referenced by the existing menu layout. Replacing the text does not
move the entry, change its icon or change the confirmation dialog's layout.

The dialog is game UI too. Pressing Yes eventually calls the eShop library
applet; pressing No never calls it. Replacing
`MID_Title_eShop_Help_Confirm` changes the question and keeps the dialog's
buttons and behavior.

## What happens on Yes

The game calls `nn::ec::ShowShopAddOnContentList`. The runtime handles that
request as library applet `0x1000014` and currently answers it as cancelled by
the player:

```text
runtime/src/services/am.cpp
  constexpr uint32_t kAppletIdShop = 0x14;
  cancelled_applet(): case kAppletIdShop: return "shop: no eShop here";
  GetResult:         kAppletCanceled for the shop applet
```

The comment at the GetResult path explains why it is cancelled: the SDK's
`ShowShopPage` does not read the 0x1010-byte return value it aborts without.
The game treats the cancellation as the player backing out of the store. That
is a deliberate offline behavior, not an unimplemented service.

The browser is therefore a **host runtime action**, not a game-code action.
There is no `ShellExecute`, `CreateProcess`, `SDL_OpenURL` or equivalent in the
runtime's game path today. The launcher's `open_url` belongs to the egui
launcher and is not available inside the game process.

## What a Trinity code mod can and cannot do

Trinity's NXP interface has UI, settings, plugin-directory file access and a
frame callback. It has no game-resource editor, no applet handler and no OS
integration. Its registry lets independent mods communicate; it does not grant
the game's applet manager a new behavior.

A legacy `NxModApi` code mod can register `edit_file` and edit a game data file
as the RomFS image is built. That makes a text mod possible in principle. The
file is zstd-compressed MSBT, not a plain text table: it has a label table, a
text table, translation/attribute tables and section alignment. The runtime has
zstd, but the repository has no MSBT writer, and the section layout is large
and version-sensitive (the USen file has multiple aligned sections, including
`LBL1`, `ATO1`, `ATR1`, `TSY1` and `TXT2`). A writer would need to preserve the
tag stream and every unrelated section and be regenerated for each language and
game build. Editing the compressed bytes in place is not generally possible
because the replacement strings have different lengths.

A RomFS replacement can carry a pre-patched `System.msbt.zst`, but that means
redistributing game text, which this project does not do. Generating it from
the player's own dump is possible, but it is a separate asset-generation
pipeline, not a Trinity plugin.

## Why the two halves are not independent

- Text alone gives a `Mods` entry that still says it opens eShop and then does
  nothing, because the applet remains cancelled.
- A browser hook alone gives a hidden browser launch from a menu still labeled
  `DLC`, with the eShop question and the eShop help text.
- Patching the menu text from the executable would require a build-specific
  offset and would not change the localized message table; it is exactly the
  kind of unsafe offset patch this project avoids.
- Changing the applet to report success would make `ShowShopPage` read a
  0x1010-byte result the runtime does not have. Returning success without that
  result risks an SDK abort or undefined game behavior. Cancelling remains the
  known-safe return.

## Safe implementation path, if it is added later

1. Add one host-side, fixed-purpose runtime setting, for example
   `[fefw] gamebanana_menu = 0` in `fefw.ini`, default off. It is not a URL
   field: the target is the constant
   `https://gamebanana.com/games/26274`.
2. When the setting is on and the shop applet starts, open the default browser
   through `ShellExecuteW(nullptr, L"open", kGameBananaUrl, nullptr, nullptr,
   SW_SHOWNORMAL)` on Windows. Do not build a command line and do not use
   `system()`; that avoids shell and argument injection. Keep the existing
   `kAppletCanceled` result so the game's `ShowShopPage` path stays on its
   known-safe branch. If `ShellExecuteW` returns ≤ 32, log the failure at WARN
   and leave the dialog result unchanged.
3. Generate the text override locally from the player's dump: parse the MSBT,
   replace the four `MID_Title_eShop*` labels in every `Msg/<language>` file,
   preserve every other section and tag, recompress, and install it as a RomFS
   override. Never ship the generated file or the game's text. Use `Mods` for
   `MID_Title_eShop` and `Do you want to open GameBanana?` for
   `MID_Title_eShop_Help_Confirm`; update the help/restart text or leave it
   out of the visible path.
4. Gate the piece on an explicit opt-in and show in the launcher that it is a
   host feature, not a normal mod. The current launcher has no such toggle.
5. Test on the exact update/build: launch the menu, confirm the label and
   dialog, press No (no browser, returns to the menu), press Yes (the default
   browser opens exactly the GameBanana URL), then close the browser and
   confirm the game returns to the menu without a crash or a stuck applet.
   Repeat in every supported language installed by the player. A headless run
   can test the browser helper in isolation but cannot test the menu.

## Closest viable alternative today

The launcher already links the game's GameBanana page and can browse its mod
list. That is the safe, current route: use **Mods → Install → GameBanana** to
find mods, and use the [GameBanana game page](https://gamebanana.com/games/26274)
in a browser. It does not replace the in-game DLC entry, but it requires no
game-asset rewrite, no executable patch and no host behavior change.

## Evidence

- Exact labels and values: `E:/FEFW/romfs/Msg/USen/System.msbt.zst`, read with
  `EmblemWeave/.inspect/fefw-editor/msbt.py`; file hash and language list above.
- Shop applet path: `runtime/src/services/am.cpp`, `kAppletIdShop`,
  `cancelled_applet` and the `GetResult` handler.
- No browser launch in the runtime game path: source search for `ShellExecute`,
  `CreateProcess`, `SDL_OpenURL` and `open_url` under `runtime/src` and
  `runtime/games`; the only hits are build dependencies, launcher code and
  ImGui's own optional shell helper, not the game path.
- The installed game was update 131072; the runtime host was
  `E:\EmblemWeave\data\play\fefw.exe` with SHA-256
  `47c00cf895f8375d8a426e48e7bc31d8d14993118fe2ca4ad39aa45303b0af0c`. This
  investigation did not perform a windowed menu interaction, so it does not
  claim a visual result.
