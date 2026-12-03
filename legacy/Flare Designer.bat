@echo off
rem Double-click to open the Acty Flare Designer window
where pyw >nul 2>nul && (start "" pyw "%~dp0Flare Designer.pyw" & exit /b)
start "" pythonw "%~dp0Flare Designer.pyw"
