@echo off
cd /d %~dp0
del /q votes.json 2>nul
start http://localhost:5000
python compare.py