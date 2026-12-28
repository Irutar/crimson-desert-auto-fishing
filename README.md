# Crimson Desert Auto-Fishing

Clean-room **ASI mod** for *Crimson Desert* that automates the fishing minigame:
hook a fish and the mod skips the reel/struggle minigame for you.

**Status:** in development — research complete, binary verification in progress.
No binary release exists yet; see [`docs/STATUS.md`](docs/STATUS.md) for the live snapshot.

## Target game build

The mod is built for exactly one executable and refuses to touch anything else:

| | |
| --- | --- |
| Game | Crimson Desert (Steam) |
| Game build | `2.07.03` |
| Executable | `bin64\CrimsonDesert.exe` |
| EXE file version | `1.0.0.4090` |
| EXE size | 326,183,832 bytes |
| SHA-256 | `0B51531CCD56E3699C6AEE3101171CA3379A506ED5857308C35D35FB7859FE1E` |

## Planned features

- **Skip the reel minigame** after a fish is hooked (core feature)
- **Optional full auto-fishing** — auto-cast and auto-hook mode, opt-in and off by default
- **INI configuration** (`AutoFishing.ini`)
- **Version guard** — refuses to hook unsupported game builds
- **Logging** — diagnostic log file (`AutoFishing.log`)

## Installation

1. Find your game folder, e.g. `C:\SteamLibrary\steamapps\common\Crimson Desert\bin64`.
2. Copy `AutoFishing.asi` and `AutoFishing.ini` into `bin64`.
3. Make sure an ASI loader is active. The usual `winmm.dll` ASI loader is
   already present in `bin64`; this mod does not ship or replace it.
4. Launch the game. Do not modify or overwrite other mods or loader files in `bin64`.

To uninstall, delete `AutoFishing.asi`, `AutoFishing.ini`, and `AutoFishing.log`
from `bin64`.

After launching, check `AutoFishing.log` in `bin64`: it records the detected
game build and whether the hooks installed successfully.

### Compatibility

Do not use together with other fishing ASIs (e.g., Fishbane, Demi's Easy
Fishing, Auto Fishing) — they hook the same fishing functions. Keep only one
fishing mod installed in `bin64` at a time.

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

The script builds `build\CrimsonDesertAutoFishing.asi` and copies it with
`CrimsonDesertAutoFishing.ini` into `dist\`.

## Documentation

- [`docs/STATUS.md`](docs/STATUS.md) — live project status, milestones, and issue tracking
- [`docs/research/RESEARCH_FINDINGS.md`](docs/research/RESEARCH_FINDINGS.md) — research summary: existing mods, game build timeline, reference findings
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
