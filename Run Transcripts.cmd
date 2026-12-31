@echo off
setlocal
set PYTHONDONTWRITEBYTECODE=1
title YouTube Transcript Tasker
set "TASKER_DESKTOP=%~dp0.tasker\scripts\desktop.py"
if not exist "%TASKER_DESKTOP%" set "TASKER_DESKTOP=%~dp0scripts\desktop.py"
if not exist "%TASKER_DESKTOP%" goto missing_files
if defined YOUTUBE_TASKER_PYTHON goto use_override
where py >nul 2>nul
if not errorlevel 1 goto use_py
where python >nul 2>nul
if not errorlevel 1 goto use_python
echo Python 3.10 or newer is required. Install Python, then open this launcher again.
if "%~1"=="" pause
exit /b 1
:use_override
"%YOUTUBE_TASKER_PYTHON%" "%TASKER_DESKTOP%" %*
goto finished
:use_py
py -3 "%TASKER_DESKTOP%" %*
goto finished
:use_python
python "%TASKER_DESKTOP%" %*
goto finished
:missing_files
echo Keep this launcher inside the complete YouTube Transcript Tasker folder.
if "%~1"=="" pause
exit /b 1
:finished
set "TASKER_EXIT=%ERRORLEVEL%"
if "%~1"=="" if not "%TASKER_EXIT%"=="0" pause
exit /b %TASKER_EXIT%
