@echo off
rem Builds both CrimsonDesertAutoFishing profiles (x64 DLL, static CRT, vendored MinHook):
rem   consumer    -> dist\CrimsonDesertAutoFishing.asi   (default; zero-config, zero-log;
rem                  config.cpp/logger.cpp not compiled or linked; no INI packaged)
rem   diagnostics -> dist\diagnostics\CrimsonDesertAutoFishing.asi + .ini
rem                  (/DAF_DIAGNOSTICS; INI config + log file support)
rem Usage: scripts\build-mod.bat   (from any directory)
rem
rem MSVC x64 toolchain discovery order:
rem   1. cl.exe already on PATH (shell/CI already initialized with vcvars64)
rem   2. %VCVARS64% if set to an existing vcvars64.bat
rem   3. vswhere.exe -> latest Visual Studio with the VC++ x64 toolset
rem   4. common Visual Studio install locations
setlocal EnableExtensions

set "ROOT=%~dp0.."
pushd "%ROOT%" || (
    echo [build] ERROR: cannot enter repository root "%ROOT%"
    exit /b 1
)

where cl.exe >nul 2>nul
if not errorlevel 1 goto :msvc_ready

rem --- 1) explicit override via VCVARS64 ---
if not defined VCVARS64 goto :discover_vswhere
if exist "%VCVARS64%" goto :try_env_vcvars
echo [build] WARNING: VCVARS64 is set but does not exist: "%VCVARS64%"
goto :discover_vswhere

:try_env_vcvars
call :init_msvc "%VCVARS64%"
if not errorlevel 1 goto :msvc_ready
echo [build] ERROR: failed to initialize MSVC using VCVARS64="%VCVARS64%"
goto :build_fail_exit

rem --- 2) Visual Studio Installer (vswhere) ---
rem vswhere output goes through a file under build\ because the default
rem "%ProgramFiles(x86)%" path contains ')' which breaks for /f's in (...).
:discover_vswhere
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" goto :discover_common
if not exist build mkdir build
"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath > "build\vswhere.txt" 2>nul
set "VSINSTALL="
if exist "build\vswhere.txt" set /p VSINSTALL=<"build\vswhere.txt"
del "build\vswhere.txt" >nul 2>nul
if not defined VSINSTALL goto :discover_common
if not exist "%VSINSTALL%\VC\Auxiliary\Build\vcvars64.bat" goto :discover_common
call :init_msvc "%VSINSTALL%\VC\Auxiliary\Build\vcvars64.bat"
if not errorlevel 1 goto :msvc_ready
echo [build] ERROR: failed to initialize MSVC from vswhere install "%VSINSTALL%"
goto :build_fail_exit

rem --- 3) common install locations (scan version and edition folders) ---
:discover_common
for /d %%V in ("%ProgramFiles%\Microsoft Visual Studio\*") do (
    call :try_install_dir "%%~V"
    if not errorlevel 1 goto :msvc_ready
)
for /d %%V in ("%ProgramFiles(x86)%\Microsoft Visual Studio\*") do (
    call :try_install_dir "%%~V"
    if not errorlevel 1 goto :msvc_ready
)
goto :no_msvc

:try_install_dir
rem %1 = Visual Studio version directory (e.g. ...\Microsoft Visual Studio\18)
for /d %%E in ("%~1\*") do (
    if exist "%%~E\VC\Auxiliary\Build\vcvars64.bat" (
        call :init_msvc "%%~E\VC\Auxiliary\Build\vcvars64.bat"
        if not errorlevel 1 exit /b 0
    )
)
exit /b 1

:init_msvc
echo [build] Initializing MSVC x64 environment from "%~1" ...
call "%~1" >nul
if errorlevel 1 exit /b 1
where cl.exe >nul 2>nul
if errorlevel 1 exit /b 1
exit /b 0

:no_msvc
echo [build] ERROR: MSVC x64 toolchain not found.
echo [build]        Tried: cl.exe on PATH, %%VCVARS64%%, vswhere.exe, and common Visual Studio install paths.
echo [build]        Install Visual Studio with the "Desktop development with C++" workload, or set
echo [build]        VCVARS64 to the full path of your vcvars64.bat, then re-run this script.
goto :build_fail_exit

:build_fail_exit
popd
endlocal
exit /b 1

:msvc_ready
set "MH=third_party\minhook"
set "OBJ_MH=build\obj\minhook"
set "OBJ_CONSUMER=build\obj\consumer"
set "OBJ_DIAG=build\obj\diagnostics"
set "OUT_CONSUMER=build\consumer\CrimsonDesertAutoFishing.asi"
set "OUT_DIAG=build\diagnostics\CrimsonDesertAutoFishing.asi"

if exist build rmdir /s /q build
if exist dist\CrimsonDesertAutoFishing.asi del /q dist\CrimsonDesertAutoFishing.asi
if exist dist\CrimsonDesertAutoFishing.ini del /q dist\CrimsonDesertAutoFishing.ini
if exist dist\diagnostics\CrimsonDesertAutoFishing.asi del /q dist\diagnostics\CrimsonDesertAutoFishing.asi
if exist dist\diagnostics\CrimsonDesertAutoFishing.ini del /q dist\diagnostics\CrimsonDesertAutoFishing.ini
mkdir "%OBJ_MH%" || goto :fail
mkdir "%OBJ_CONSUMER%" || goto :fail
mkdir "%OBJ_DIAG%" || goto :fail
mkdir "build\consumer" || goto :fail
mkdir "build\diagnostics" || goto :fail
if not exist dist mkdir dist || goto :fail
if not exist dist\diagnostics mkdir dist\diagnostics || goto :fail

echo [build] Compiling MinHook (C, x64, static CRT)...
cl /nologo /c /O2 /MT /Gy /W3 /TC /DNDEBUG /DWIN32_LEAN_AND_MEAN ^
   /I"%MH%\include" /I"%MH%\src" /I"%MH%\src\hde" ^
   "/Fo:%OBJ_MH%\\" ^
   "%MH%\src\hook.c" "%MH%\src\buffer.c" "%MH%\src\trampoline.c" "%MH%\src\hde\hde64.c" "%MH%\src\hde\hde32.c"
if errorlevel 1 goto :fail

echo [build] Compiling CONSUMER sources (C++17, x64, static CRT; no AF_DIAGNOSTICS, no config.cpp/logger.cpp)...
cl /nologo /c /O2 /MT /Gy /W4 /std:c++17 /EHsc /DNDEBUG /DUNICODE /D_UNICODE /DWIN32_LEAN_AND_MEAN /D_CRT_SECURE_NO_WARNINGS ^
   /I"%MH%\include" /Isrc ^
   "/Fo:%OBJ_CONSUMER%\\" ^
   src\hooks.cpp src\main.cpp src\state.cpp src\targets.cpp src\version_guard.cpp
if errorlevel 1 goto :fail

echo [build] Compiling DIAGNOSTICS sources (C++17, x64, static CRT; /DAF_DIAGNOSTICS, config.cpp + logger.cpp)...
cl /nologo /c /O2 /MT /Gy /W4 /std:c++17 /EHsc /DNDEBUG /DAF_DIAGNOSTICS /DUNICODE /D_UNICODE /DWIN32_LEAN_AND_MEAN /D_CRT_SECURE_NO_WARNINGS ^
   /I"%MH%\include" /Isrc ^
   "/Fo:%OBJ_DIAG%\\" ^
   src\config.cpp src\hooks.cpp src\logger.cpp src\main.cpp src\state.cpp src\targets.cpp src\version_guard.cpp
if errorlevel 1 goto :fail

set "MH_OBJS=%OBJ_MH%\hook.obj %OBJ_MH%\buffer.obj %OBJ_MH%\trampoline.obj %OBJ_MH%\hde64.obj %OBJ_MH%\hde32.obj"

echo [build] Linking CONSUMER ASI (no logger/config; /OPT:REF /OPT:ICF)...
link /nologo /DLL /SUBSYSTEM:WINDOWS /MACHINE:X64 /RELEASE /OPT:REF /OPT:ICF ^
   /OUT:"%OUT_CONSUMER%" /IMPLIB:"build\consumer\CrimsonDesertAutoFishing.lib" ^
   "%OBJ_CONSUMER%\hooks.obj" "%OBJ_CONSUMER%\main.obj" "%OBJ_CONSUMER%\state.obj" ^
   "%OBJ_CONSUMER%\targets.obj" "%OBJ_CONSUMER%\version_guard.obj" ^
   %MH_OBJS% bcrypt.lib
if errorlevel 1 goto :fail

echo [build] Linking DIAGNOSTICS ASI (/DAF_DIAGNOSTICS; /OPT:REF /OPT:ICF)...
link /nologo /DLL /SUBSYSTEM:WINDOWS /MACHINE:X64 /RELEASE /OPT:REF /OPT:ICF ^
   /OUT:"%OUT_DIAG%" /IMPLIB:"build\diagnostics\CrimsonDesertAutoFishing.lib" ^
   "%OBJ_DIAG%\config.obj" "%OBJ_DIAG%\hooks.obj" "%OBJ_DIAG%\logger.obj" "%OBJ_DIAG%\main.obj" ^
   "%OBJ_DIAG%\state.obj" "%OBJ_DIAG%\targets.obj" "%OBJ_DIAG%\version_guard.obj" ^
   %MH_OBJS% bcrypt.lib
if errorlevel 1 goto :fail

copy /Y "%OUT_CONSUMER%" "dist\CrimsonDesertAutoFishing.asi" >nul || goto :fail
copy /Y "%OUT_DIAG%" "dist\diagnostics\CrimsonDesertAutoFishing.asi" >nul || goto :fail
copy /Y "config\CrimsonDesertAutoFishing.ini" "dist\diagnostics\CrimsonDesertAutoFishing.ini" >nul || goto :fail

echo [build] OK: dist\CrimsonDesertAutoFishing.asi (consumer: single file, zero-config, zero-log)
echo [build] OK: dist\diagnostics\CrimsonDesertAutoFishing.asi (diagnostics)
echo [build] OK: dist\diagnostics\CrimsonDesertAutoFishing.ini (diagnostics template)
popd
endlocal
exit /b 0

:fail
echo [build] FAILED
popd
endlocal
exit /b 1
