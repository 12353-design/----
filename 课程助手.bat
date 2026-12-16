@echo off
rem 课程助手启动器：双击后静默启动本地服务，并打开一个独立的应用窗口
setlocal
set "ROOT=%~dp0"
if not exist "%ROOT%app\run_app.pyw" set "ROOT=C:/Users/admin/Desktop/课程助手/"
set "PYW=C:/Users/admin/.workbuddy/binaries/python/versions/3.13.12/pythonw.exe"
if not exist "%PYW%" set "PYW=pythonw.exe"
start "" "%PYW%" "%ROOT%app\run_app.pyw"
exit
