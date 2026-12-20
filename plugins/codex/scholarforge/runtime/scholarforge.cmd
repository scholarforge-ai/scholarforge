@echo off
rem ScholarForge MCP entry point on Windows (MCP clients resolve "runtime/scholarforge" to this file).
rem stdout carries the MCP protocol: nothing else may be printed on it.
rem Normal start: runs proxy.py with the private Python. First start: bootstrap.ps1 -Relay answers the MCP
rem handshake while it downloads that Python (about 22 MB, checksum-verified), then hands over to proxy.py.
rem With arguments (e.g. --setup from a terminal) the download runs without the relay.
setlocal EnableExtensions DisableDelayedExpansion
set "SF_HERE=%~dp0"
if defined SCHOLARFORGE_RUNTIME_DIR (
  set "SF_ROOT=%SCHOLARFORGE_RUNTIME_DIR%\runtime"
) else if defined CLAUDE_PLUGIN_DATA (
  set "SF_ROOT=%CLAUDE_PLUGIN_DATA%\runtime"
) else (
  set "SF_ROOT=%LOCALAPPDATA%\ScholarForge\runtime"
)
if defined SCHOLARFORGE_PYTHON (
  set "SF_PY=%SCHOLARFORGE_PYTHON%"
  goto run
)
set "SF_PYVER="
for /f "usebackq tokens=1,2" %%a in ("%SF_HERE%python.lock") do if "%%a"=="version" set "SF_PYVER=%%b"
if not defined SF_PYVER (
  echo [scholarforge-bootstrap] python.lock has no version line 1>&2
  exit /b 1
)
set "SF_PY=%SF_ROOT%\python-%SF_PYVER%\python.exe"
if exist "%SF_PY%" goto run
if not "%~1"=="" goto fetch
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%SF_HERE%bootstrap.ps1" -Root "%SF_ROOT%" -Relay
exit /b %ERRORLEVEL%
:fetch
powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%SF_HERE%bootstrap.ps1" -Root "%SF_ROOT%" 1>&2
if errorlevel 1 exit /b 1
:run
"%SF_PY%" -I -X utf8 "%SF_HERE%proxy.py" %*
exit /b %ERRORLEVEL%
