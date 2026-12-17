# AutoShaders

Switches the ReShade preset in Dead by Daylight based on the map name shown in the bottom-left corner at match start.

Reads the screen only (screen capture + OCR). Does not read game memory, inject into the game, or touch game files. The only file it edits is `ReShade.ini`.

## Install
Double-click `setup.bat`: it installs Python 3.11 with winget if it is missing, then the dependencies. Epic and Steam paths are both in `config.json` (`reshade_dirs`); add yours if your game is installed somewhere else. Or by hand:
```
python3.11 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Use
Double-click `AutoShaders.bat`: a terminal opens and shows the logs live (game detected, searching for map, map found, shader applied, errors).

- Start it **before the game** at least once. With the game closed, it writes the preset shortcuts (F13–F24, Ctrl/Shift+F13–F24) into `ReShade.ini` and sets the startup preset to `default_preset` (Gamma). It does this again every time the game closes. The original file is backed up once as `ReShade.ini.bak`.
- In game: when the map name is recognized, the script presses that preset's key. If the text matches no map, it applies Gamma.

## Config (`config.json`)
- `maps`: text shown on screen (map name or realm name) → preset file. Matching is fuzzy; when several entries match, the longest one wins.
- `capture`: area to capture, as fractions of the screen.
- `threshold`: fuzzy-match score (0–100).
- `cooldown_s`: pause after a map is recognized.

Test: `.venv\Scripts\python test_match.py`
