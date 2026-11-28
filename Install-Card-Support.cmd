@echo off
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -m pip install "Pillow>=11" pillow-heif
) else (
  python -m pip install "Pillow>=11" pillow-heif
)
pause
