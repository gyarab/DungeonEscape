@echo off
rem Dungeon Escape: get the latest version, start the local server and open the game.
rem Double-click this file. It works inside a clone of the repository, or on its own
rem (it then clones into %USERPROFILE%\DungeonEscape).
rem Optional: set DE_DIR (game folder), DE_PORT (default 8080), DE_NOOPEN=1 (no browser).

rem "git pull" may replace this file while it runs, so continue from a temporary copy.
if "%~1"=="--copied" goto main
copy /y "%~f0" "%TEMP%\dungeon-escape-play.cmd" >nul && "%TEMP%\dungeon-escape-play.cmd" --copied "%~dp0."
echo Could not copy the script to %TEMP%.
goto fail

:main
setlocal
set "REPO_URL=https://github.com/gyarab/DungeonEscape.git"
set "REPO=%USERPROFILE%\DungeonEscape"
if exist "%~f2\.git" if exist "%~f2\tools\serve.mjs" set "REPO=%~f2"
if defined DE_DIR set "REPO=%DE_DIR%"
set "PORT=8080"
if defined DE_PORT set "PORT=%DE_PORT%"
set "URL=http://127.0.0.1:%PORT%/"

where git >nul 2>nul
if errorlevel 1 (
  echo Git is not installed. Run:  winget install Git.Git
  echo Then open this script again.
  goto fail
)
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js is not installed. Run:  winget install OpenJS.NodeJS.LTS
  echo Then open this script again.
  goto fail
)
node -e "process.exit(parseInt(process.versions.node, 10) >= 18 ? 0 : 1)"
if errorlevel 1 (
  echo Node.js 18 or newer is needed. Run:  winget upgrade OpenJS.NodeJS.LTS
  goto fail
)

if exist "%REPO%\.git" goto update

echo Downloading the game to %REPO% ...
git clone --filter=blob:none --no-checkout %REPO_URL% "%REPO%"
if errorlevel 1 (
  echo Download failed. The repository is private: sign in to GitHub when asked,
  echo with an account that has access to it.
  goto fail
)
rem Skip the large source art and audio, which the game never loads.
git -C "%REPO%" sparse-checkout set --no-cone "/*" "!/ClaudeTextures/" "!/ClaudeSounds/"
if errorlevel 1 goto fail
git -C "%REPO%" checkout main
if errorlevel 1 goto fail
goto serve

:update
echo Checking for updates in %REPO% ...
git -C "%REPO%" pull --ff-only --no-stat
if errorlevel 1 echo Could not update. Starting the version you already have.

:serve
if not exist "%REPO%\tools\serve.mjs" (
  echo %REPO% does not contain the game. Rename or delete that folder and try again.
  goto fail
)

rem If the game is already being served on this port, only open it.
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 '%URL%'; if ($r.Content -match 'Dungeon Escape') { exit 0 } } catch {}; exit 1"
if errorlevel 1 goto start
echo The game is already running at %URL%
if not defined DE_NOOPEN start "" "%URL%"
exit /b 0

:start
rem Open the browser as soon as the server answers.
if not defined DE_NOOPEN start "" /b powershell -NoProfile -Command "foreach ($i in 1..30) { try { $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 '%URL%'; Start-Process '%URL%'; break } catch { Start-Sleep -Milliseconds 500 } }"
echo Close this window or press Ctrl+C to stop the game server.
node "%REPO%\tools\serve.mjs" --port=%PORT%
if not errorlevel 1 exit /b 0
echo The server stopped with an error. If port %PORT% is in use, close the program using it.

:fail
pause
exit /b 1
