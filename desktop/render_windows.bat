@echo off
cd /d "%~dp0"
set "BLENDER=blender"
for /d %%D in ("%ProgramFiles%\Blender Foundation\Blender*") do set "BLENDER=%%D\blender.exe"
"%BLENDER%" -b --factory-startup -P make_video.py -- %*
pause
