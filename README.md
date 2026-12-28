# Crimson Desert Auto-Fishing

Clean-room **ASI mod** for *Crimson Desert* that skips the reel/struggle minigame
after you hook a fish.

> **Not hands-free auto-fishing.** You still cast and hook manually. The mod
> only skips the reel/struggle minigame once a fish is hooked.

**Status:** in development — the consumer build is prepared and passes all
automated checks, but it is not release-ready: the in-game smoke test and the
consumer-build retest are pending. No public release exists yet; see
[`docs/STATUS.md`](docs/STATUS.md) for the live snapshot.

## Target game build

The mod is built for exactly one executable. On any other build it does nothing
and the game stays vanilla:

| | |
| --- | --- |
| Game | Crimson Desert (Steam) |
| Game build | `2.07.03` |
| Executable | `bin64\CrimsonDesert.exe` |
| EXE file version | `1.0.0.4090` |
| EXE size | 326,183,832 bytes |
| SHA-256 | `0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E` |

## Consumer build — one file, zero config, zero logs

The consumer release (not yet published) is a single file:
**`CrimsonDesertAutoFishing.asi`**.

- **No INI, no log file, no disk writes.** Logging is compiled out of the
  consumer build — it creates no log file, opens no log handle, and writes
  nothing to disk.
- **Automatic activation.** The ASI loader loads the mod at game launch; it
  verifies the game build, installs its hooks, and acts only while you fish.
- **Fail-closed.** On an unsupported game build the mod does nothing and the
  game stays vanilla.
- **No in-game menu, hotkey, overlay, or indicator.** The caught fish is your
  confirmation that it is active.

Built-in behavior (internal constants, not configurable): skip the
reel/struggle minigame after a manual hook; 350 ms catch settle delay; 15,000 ms
watchdog timeout.

## Installation

1. Close Crimson Desert and back up your saves. Confirm the game is build
   **2.07.03** / `CrimsonDesert.exe` **1.0.0.4090**.
2. Confirm an **ASI loader** is installed in `...\Crimson Desert\bin64` (for
   example Ultimate ASI Loader's `winmm.dll`). **This project does not ship or
   install an ASI loader.**
3. Remove or disable other fishing ASIs (see Compatibility below).
4. Copy **only** `CrimsonDesertAutoFishing.asi` into
   `...\Crimson Desert\bin64` (for example
   `C:\SteamLibrary\steamapps\common\Crimson Desert\bin64`).
5. Launch the game.

No configuration file is needed, created, or modified.

### Verify it is active

Cast manually, wait for the bite, and hook the fish manually. The
reel/struggle minigame is skipped after about 350 ms and the fish is caught and
delivered to your inventory.

If the normal minigame still runs on the supported build, the mod is not
active: check that the ASI loader is present, remove conflicting fishing mods,
and confirm the game build (`CrimsonDesert.exe` file version `1.0.0.4090`).

### Disable

Close the game, then rename the ASI (for example
`CrimsonDesertAutoFishing.asi.off`), move or remove it, or toggle it off in your
mod manager. There is no in-game toggle.

### Uninstall

Delete `CrimsonDesertAutoFishing.asi` from `bin64`. If you used an earlier
test/diagnostics build, also delete any leftover `CrimsonDesertAutoFishing.ini`
or `CrimsonDesertAutoFishing.log` from `bin64`. The mod creates no registry
entries, no network traffic, and no saved state.

### Compatibility

Do not use together with other fishing ASIs (e.g., Fishbane, Demi's Easy
Fishing, Auto Fishing) — they hook the same fishing functions. Keep only one
fishing mod installed in `bin64` at a time.

### Diagnostics / test build (testing and support only)

A separate, clearly labeled diagnostics build is available for testing and
support only and is **never included in the consumer download**. It ships with
an INI file and writes a log for troubleshooting. Do not install it alongside
the consumer ASI — run only one fishing ASI at a time.

## Building from source

Requirements:

- Visual Studio with the MSVC x64 toolset and Windows SDK (developed with
  Visual Studio 18 Community)
- No package manager needed: [MinHook](https://github.com/TsudaKageyu/minhook)
  is vendored in [`third_party/minhook`](third_party/minhook) (BSD-2-Clause)

From the repository root, run the build script. It discovers the MSVC x64
toolchain automatically: `cl.exe` already on `PATH`, the `VCVARS64`
environment variable (full path to your Visual Studio `vcvars64.bat`), a
`vswhere` lookup, or common Visual Studio install locations:

```bat
scripts\build-mod.bat
```

If auto-detection fails, point `VCVARS64` at your own `vcvars64.bat` and
re-run:

```bat
set "VCVARS64=<your Visual Studio install>\VC\Auxiliary\Build\vcvars64.bat"
scripts\build-mod.bat
```

The script builds both profiles:

- **Consumer (zero-config, zero-log):** `dist\CrimsonDesertAutoFishing.asi`
- **Diagnostics / test (logging enabled):**
  `dist\diagnostics\CrimsonDesertAutoFishing.asi` and
  `dist\diagnostics\CrimsonDesertAutoFishing.ini`

## Documentation

- [`docs/STATUS.md`](docs/STATUS.md) — live project status, milestones, and issue tracking
- [`docs/research/RESEARCH_FINDINGS.md`](docs/research/RESEARCH_FINDINGS.md) — research summary: existing mods, game build timeline, reference findings
- [`docs/product/CUSTOMER_REVIEW.md`](docs/product/CUSTOMER_REVIEW.md) — customer-advocate review: consumer UX and resource policy
- [`docs/AGENT_WORKFLOW.md`](docs/AGENT_WORKFLOW.md) — how the multi-agent development setup works
- [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) — third-party licenses and research references

## Credits

- [MinHook](https://github.com/TsudaKageyu/minhook) by Tsuda Kageyu — API hooking library (BSD-2-Clause)
- Nexus Mods [Auto Fishing (mod 3589)](https://www.nexusmods.com/crimsondesert/mods/3589) by Koonie/sughoon1 — inspiration
- [necroin/crimson-desert-auto-fish](https://github.com/necroin/crimson-desert-auto-fish) — public hook findings that guided research

## Disclaimer

Unofficial fan-made project. Not affiliated with or endorsed by Pearl Abyss.
Use at your own risk; always back up your saves. Intended for single-player /
offline use only. No third-party mod binaries are redistributed.
