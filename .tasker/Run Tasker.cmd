@echo off
setlocal
set PYTHONDONTWRITEBYTECODE=1
if not exist "%~dp0scripts\tasker.py" goto missing_files
if defined YOUTUBE_TASKER_PYTHON goto use_override
where py >nul 2>nul
if not errorlevel 1 goto use_py
where python >nul 2>nul
if not errorlevel 1 goto use_python
echo Python 3.10 or newer is required. Install Python, then open this launcher again.
exit /b 1
:use_override
"%YOUTUBE_TASKER_PYTHON%" "%~dp0scripts\tasker.py" %*
goto finished
:use_py
py -3 "%~dp0scripts\tasker.py" %*
goto finished
:use_python
python "%~dp0scripts\tasker.py" %*
goto finished
:missing_files
echo Keep this launcher inside the complete YouTube Transcript Tasker folder.
exit /b 1
:finished
set "TASKER_EXIT=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %TASKER_EXIT%
