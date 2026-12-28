# Research Findings — Crimson Desert Auto-Fishing

> Compiled by the **web-research** subagent for issue #1 (closed 2026-12-28).
> Snapshot date: **2026-12-28**.

**Evidence labels**

- **[Verified]** — confirmed from the primary source(s) linked for the claim.
- **[Inferred]** — reasoned conclusion from the evidence; not directly confirmed, and
  must be validated by binary analysis before it is relied on in code.

## Executive summary

- The original Nexus mod (**#3589 "Auto Fishing"**) is pinned to **game build 2.03.02 /
  EXE 1.0.0.2976** and **refuses to run on newer builds** [Verified].
- The **current game build is 2.07.03 / EXE 1.0.0.4090** (17 Dec 2026) [Verified].
- Fishing handler **RVAs shift almost every patch**; 2.07.02 and 2.07.03 happen to share
  the same fishing addresses [Verified — CDAL].
- The **necroin reference repo** is statically clean but hooks the **wrong RVA**
  (`0x14C1C50` is `CheckFishableGimmickFromCatch`; `CheckSuccessCatchByFishing` is
  `0x14C1C00`) and has no version check [Verified — CDAL + source audit].
- **Fishbane** (Nexus #4596) proves full automation (auto-cast, auto-hook, auto-keep) is
  feasible on 2.07.x [Verified].
- All fishing ASIs hook the same functions — **never run overlapping fishing mods** [Inferred].

## Nexus Mods #3589 — "Auto Fishing"

Source: <https://www.nexusmods.com/crimsondesert/mods/3589>

| Field | Value |
| --- | --- |
| Author | Koonie |
| Uploader | sughoon1 |
| Uploaded | 25 Sep 2026 |
| Files | One file: `InstantFishingTrial` (~87 KB, Version 1) |
| Code version (per description) | v0.5 |
| Supported game | **Only 2.03.02 / EXE 1.0.0.2976** (validates executable profile) |
| Stats (2026-12-28) | 148 endorsements · 3,969 unique DLs · 5,270 total DLs · 15,165 views |

- **Behavior:** skips the struggle/reel minigame after a **manual hook**, with a
  **350 ms settling delay** [Verified — description].
- **Build gate:** newer builds log `REFUSED: executable profile mismatch`
  [Verified — user reports: build 2.04.02 on Oct 31, build 2.07.x on Dec 19].
- **DMM claim:** author comments say installing DMM is required, which contradicts the
  mod description [Verified — comments]; DMM is not actually needed for a standalone
  `bin64` ASI, so this is likely stale or copy-paste advice [Inferred].
- **Nexus HTTP 403:** direct requests hit a **Cloudflare managed challenge**
  (`Cf-Mitigated: challenge` response header), **not** a CrowdStrike block [Verified].
- A comment on **26 Dec 2026** linked necroin's GitHub repository as a "fixed build"
  [Verified].
- A community moderator called the original file safe; one user claimed an AV detection
  [Verified as reports; accuracy unknown — Inferred].

## Game build / EXE version timeline

Mapping from the Crimson Desert Address Library (**CDAL**, <https://github.com/cdal-dev/CDAL>):

| Game build | EXE file version | Date | Notes |
| --- | --- | --- | --- |
| 2.03.02 | 1.0.0.2976 | 23 Sep 2026 | Build supported by Nexus #3589 |
| 2.04.00 | 1.0.0.3392 / 1.0.0.3424 | 29 Oct 2026 | |
| 2.04.02 | 1.0.0.3446 | 30 Oct 2026 | #3589 reported refused (Oct 31) |
| 2.04.05 | 1.0.0.3479 | 1 Nov 2026 | |
| 2.04.08 | 1.0.0.3576 | 6 Nov 2026 | |
| 2.05.00 | 1.0.0.3663 | 13 Nov 2026 | Build supported by Demi's Easy Fishing |
| 2.05.01 | 1.0.0.3732 | 19 Nov 2026 | |
| 2.06.00 / 2.06.01 | 1.0.0.3840 / 1.0.0.3850 | 26 / 30 Nov 2026 | |
| 2.07.00 / 2.07.01 | 1.0.0.3999 / 1.0.0.4014 | 10 / 11 Dec 2026 | |
| 2.07.02 | 1.0.0.4084 | 17 Dec 2026 | Share fishing addresses with 2.07.03 |
| **2.07.03** | **1.0.0.4090** | **17 Dec 2026** | **Current install — our target** |

- No official patches after 2.07.03 as of 28 Dec 2026 [Verified].
- **Fishing handler RVAs shift nearly every patch**; 2.07.02 (1.0.0.4084) and 2.07.03
  (1.0.0.4090) share the same fishing addresses [Verified — CDAL].
- No patch notes indicate a minigame rewrite [Verified — patch-note review]; the fishing
  mechanic is therefore assumed stable across builds [Inferred].

## Reference repository — `necroin/crimson-desert-auto-fish`

Source: <https://github.com/necroin/crimson-desert-auto-fish>

- Single commit `6c7730c` (26 Dec 2026); **no README, no license** [Verified].
- Contents: `main.cpp`, `hydra_script.txt`, `InstantFishingFixed.asi` [Verified].
- `InstantFishingFixed.asi` is a **MinGW-w64** build of `main.cpp`; SHA-256
  `1fb4fdc12a4ff8a744e5bc40ed3ad55d1381aaf3d3004ec4ae5851e3973bdee5` [Verified].
- **Static audit** [Verified]: imports only `KERNEL32`/UCRT; no networking, no registry,
  no persistence, no cross-process injection; only file written is
  `InstantFishingFixed.log`; binary is **unsigned** and has **no version check**.
- **Critical defect** [Verified — CDAL]: the source sets `RVA_CHECK_SUCCESS = 0x14C1C50`,
  but CDAL maps `0x14C1C50` to `CheckFishableGimmickFromCatch`, while
  `CheckSuccessCatchByFishing` is at `0x14C1C00`.
- **Implication** [Inferred]: hooking the wrong function explains unreliable results.
  Our mod will use the **correct address** and add a **version guard**.

## Other fishing mods

| Mod | Nexus | Version / date | Build support | Notes |
| --- | --- | --- | --- | --- |
| **Fishbane** | [#4596](https://www.nexusmods.com/crimsondesert/mods/4596) | v1.3, 12 Dec 2026 | 2.07.x (per author) | Auto-hook, skip-fight, faster bites, auto-keep, auto-cast, bite timeout; config keys `StopKey`, `AutoCastRadius`, `ReleaseBigFish` |
| **Demi's Easy Fishing** | [#4142](https://www.nexusmods.com/crimsondesert/mods/4142) | v1.0.4, updated 13 Nov 2026 | Older 2.04.x / EXE 1.0.0.3663 | Outdated for current 2.07.x builds |
| **Quick Catch Automatic Fishing** | [#4044](https://www.nexusmods.com/crimsondesert/mods/4044) | — | — | Hidden |

- Do **not** run overlapping fishing ASIs together — they hook the same fishing
  functions [Inferred].

## Modding stack

- **Ultimate ASI Loader** — loaded as `winmm.dll` (local version **v10.0.2**)
  [Verified — local `bin64` inspection]. Upstream:
  <https://github.com/ThirteenAG/Ultimate-ASI-Loader>. Best practice: export
  `InitializeASI` or start a worker thread; avoid substantial work inside `DllMain`
  (loader lock) [Verified — loader documentation/practice].
- **DMM** = *Definitive Mod Manager*; it is **not required** for a standalone `bin64`
  ASI [Verified — tool definition; Inferred — requirement claim is unnecessary].
- **MinHook** — vendored source in `third_party/minhook`, **BSD-2-Clause**, upstream
  commit `e1a9a8d` [Verified — `third_party/minhook/LICENSE.txt`]. `THIRD_PARTY_NOTICES.md`
  and `README.md` both state BSD-2-Clause (accurate).
- **CDAL address library** (`cdal-dev/CDAL`) — maps stable IDs to per-build RVAs; could
  power future build updates [Verified].
- **MasterLooter** mod notes a MinHook `CloseHandle` → `NtClose` guard for coexistence
  [Verified — mod notes].
- **CrimsonModMenu** and **GlintSpotter** are source-available community references
  [Verified].

## Fishing mechanics & automation scope

- Loop: **cast** (hold LT/L2, release) → **wait for bite** → **hook** (RT/R2 or
  right-click) → **struggle/reel** (counter-stick / WASD, then mouse wheel / right-stick
  clockwise) → **catch/release** [Verified — game/community documentation].
- Action strings: `FishingReelPress`, `FishingReelRoll` [Verified].
- Fishbane proves **full automation (auto-hook, auto-cast, auto-keep) is feasible**
  [Verified — mod listing].
- Scripted quest fishing may bypass mods [Inferred — community reports].
- Crimson Desert is a **single-player** game (Denuvo anti-tamper, no kernel anti-cheat);
  modding remains unofficial [Verified].

## Implications for our mod

1. Hook the **correct** function: `CheckSuccessCatchByFishing` at `0x14C1C00` on 2.07.03
   (CDAL), **not** necroin's `0x14C1C50`.
2. **Version-gate every hook**: require EXE version `1.0.0.4090` (game build 2.07.03)
   plus verified byte patterns — RVAs shift almost every patch.
3. Ship as a **standalone ASI** (no DMM requirement), loaded by the existing `winmm.dll`
   Ultimate ASI Loader.
4. Log to `bin64\CrimsonDesertAutoFishing.log`.
5. **No** network, registry, or persistence behavior.
6. Warn about conflicts with other fishing ASIs (Fishbane, Demi's Easy Fishing, Auto Fishing).
7. Keep auto-cast / auto-hook **optional and off by default** (feasible per Fishbane).
8. Consider CDAL IDs to ease future build updates.

## Open questions for binary analysis (issue #2)

- Confirm `0x14C1C00` is `CheckSuccessCatchByFishing` and `0x14C1C50` is
  `CheckFishableGimmickFromCatch` in `CrimsonDesert.exe` 1.0.0.4090.
- Confirm the 9 hook points, byte signatures, state-machine fields, and the 350 ms delay.
- Verify input-injection feasibility for auto-cast / auto-hook (action strings above).

## Sources

- Nexus Mods #3589 "Auto Fishing": <https://www.nexusmods.com/crimsondesert/mods/3589>
- Nexus Mods #4596 "Fishbane": <https://www.nexusmods.com/crimsondesert/mods/4596>
- Nexus Mods #4142 "Demi's Easy Fishing": <https://www.nexusmods.com/crimsondesert/mods/4142>
- Nexus Mods #4044 "Quick Catch Automatic Fishing": <https://www.nexusmods.com/crimsondesert/mods/4044>
- necroin/crimson-desert-auto-fish: <https://github.com/necroin/crimson-desert-auto-fish>
- CDAL address library: <https://github.com/cdal-dev/CDAL>
- Ultimate ASI Loader: <https://github.com/ThirteenAG/Ultimate-ASI-Loader>
