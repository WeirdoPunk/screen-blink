@echo off
rem screen-blink 静默启动器 (无控制台; F10 退出)
rem 参数透传: blink.bat -m 0,1 --hold 0.8 --gap 4
start "" pythonw "%~dp0blink.py" %*