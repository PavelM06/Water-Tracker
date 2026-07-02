@echo off
echo Creating WaterTracker.exe...
pyinstaller --onefile --windowed --name WaterTracker --hidden-import=pystray --hidden-import=plyer --hidden-import=PIL --hidden-import=winreg water_tracker.py
echo Done!
pause