@echo off
rem NOVA launcher for Windows: runs the interpreter from this repository.
set "NOVA_HOME=%~dp0.."
set "PYTHONPATH=%NOVA_HOME%;%PYTHONPATH%"
python -m nova %*
