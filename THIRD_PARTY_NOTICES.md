# Third-Party Notices

This project is an independent, clean-room reimplementation. It redistributes
source code from one third-party library (MinHook) and cites public research
from the Crimson Desert modding community. **No third-party mod binaries are
redistributed** in this repository or in its release archives.

## MinHook (vendored source)

- **Project:** MinHook — The Minimalistic API Hooking Library for x64/x86
- **Author:** Tsuda Kageyu, with contributions from Michael Maltsev and Andrey Unis (see `third_party/minhook/AUTHORS.txt`)
- **Upstream:** <https://github.com/TsudaKageyu/minhook> (vendored at commit `e1a9a8d`)
- **Location in this repository:** `third_party/minhook/`
- **License:** BSD 2-Clause ("Simplified BSD License"). The full, authoritative
  license text is in [`third_party/minhook/LICENSE.txt`](third_party/minhook/LICENSE.txt).
  MinHook also bundles portions of the Hacker Disassembler Engine
  (Copyright (c) 2008-2009, Vyacheslav Patkov), covered by that same license file.

Copyright (C) 2009-2017 Tsuda Kageyu. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

> **Note:** the upstream `build/` folder of MinHook (Visual Studio and MinGW
> project files) is not tracked in git because the repository-wide `.gitignore`
> ignores `build/` directories. Build MinHook from source using
> `third_party/minhook/CMakeLists.txt` (or re-clone upstream if you need the
> IDE project files).

## Research references (no code or binaries redistributed)

This project is an independent reimplementation inspired by publicly available
research on Crimson Desert fishing automation:

- **Nexus Mods — Auto Fishing (mod 3589)** by Koonie/sughoon1:
  <https://www.nexusmods.com/crimsondesert/mods/3589> — behavior and feature
  inspiration only; no files from the mod are used or redistributed.
- **necroin/crimson-desert-auto-fish:**
  <https://github.com/necroin/crimson-desert-auto-fish> — hook-point findings
  consulted as research reference only; no code is copied.

All hooks, offsets, and implementation code in this repository are written from
scratch and independently verified against Crimson Desert build 1.0.0.4090.

## Trademarks

Crimson Desert and all related trademarks are the property of Pearl Abyss.
This project is unofficial and is not affiliated with or endorsed by Pearl Abyss.
