# EmblemWeave 0.1.43 release material

> **Published 2026-11-28.** 0.1.43 is the current public release; the `v0.1.43` tag and GitHub release are live. Issue replies remain manual.

This folder groups the release-facing material for 0.1.43:

| Document | What it is |
| --- | --- |
| [0.1.43 changelog](../../changelog/0.1.43.md) | The user-facing release notes and the verification table. |
| [Issue map](ISSUE_MAP.md) | What 0.1.43 changes for each open issue, with commit references and an explicit status. |
| [Publication checklist](PUBLICATION_CHECKLIST.md) | The ordered steps for tag, release assets, site, mirrors, fallback and issue replies. |
| [Publication evidence](PUBLICATION_EVIDENCE.md) | Final asset hashes, live URLs, mirror commits and verification timestamps. |
| [Launcher guide](../../LAUNCHER_GUIDE.md) | First run, build, play, saves, mods and updates. |
| [F1 menu guide](../../F1_MENU_GUIDE.md) | The engine's settings overlay, tab by tab. |
| [Save recovery](../../SAVE_RECOVERY_GUIDE.md) | Adopting an orphan save, profiles and stamped slots. |

## What is and is not confirmed

- **#115** (Windows SDK build failure) is the only issue this material treats as a confirmed code/build fix: the 0.1.43 release builds with Windows SDK 10.0.19041.0 and 10.0.28000.0, 634/634 targets each, and links `fefw.exe`.
- **#117** (Obelisk Chamber freeze) has the single-lock fix integrated and passed an isolated live retest across Theodora, Cai, Dietrich and Leda, including the Eagle panel closing to the chamber with B; the replay chapter-select back-out remains untested and the issue is not reporter-confirmed.
- **#79 Report C** (route completion) is **not fully confirmed**. The reporter's `otherdata.zip` now shows the account on the old stamped tutorial autosave and a newer post-route backup that boots to the title with Continue enabled; a new Play guard refuses to promote the stale stamped file over that backup and points the player to Saves. The route-completed save → normal exit → restart → Continue sequence itself still has no captured reporter session. The save-discovery, stamped-slot, locking and atomic-commit improvements remain tested but unconfirmed for that field cycle.
- **#76**, **#77**, **#59**, **#70/#75**, **#37/#41**, **#29** and **#7** have partial, unconfirmed or unsupported status as recorded in the issue map. Do not describe them as fixed.

The issue map is traceability, not a promise. No issue was commented on, closed or relabelled while preparing this material.

## Publication status

The tag, GitHub release, checked-in pointers and fallback asset set are published together; their verification order is in [PUBLICATION_CHECKLIST.md](PUBLICATION_CHECKLIST.md). Issue replies are manual and are not sent by the release script.

See [PUBLICATION_CHECKLIST.md](PUBLICATION_CHECKLIST.md) for the exact order.
