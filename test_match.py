import json
from pathlib import Path

from autoshaders import hotkeys, match

cfg = json.loads(Path(__file__).with_name("config.json").read_text(encoding="utf-8"))
m, t = cfg["maps"], cfg["threshold"]

# real easyocr output from samples/
assert match("DISTURBED WARD CROTUS PRENN ASYLUM", m, t) == "05.STX.Crotus Prenn.ini"
assert match("THE UNDERGROUND COMPLEX HAWKINS NATIONAL LABORATORY", m, t) == "10.STX.Hawkins.ini"
assert match("BADHAM PRESCHOOL | SPRINGWOOD", m, t) == "21.STX.Springwood.ini"
# OCR noise, accents, longest-alias tie-break
assert match("HAWKlNS NATI0NAL LABORATORY", m, t) == "10.STX.Hawkins.ini"
assert match("LÉRY'S MEMORIAL INSTITUTE", m, t) == "11.STX.Léry's.ini"
assert match("ORMOND LAKE MINE MOUNT ORMOND", m, t) == "16.STX.Ormond Lake.ini"
assert match("MOUNT ORMOND RESORT MOUNT ORMOND", m, t) == "15.STX.Ormond.ini"
assert match("MATCH DETAILS", m, t) is None

keys = hotkeys(sorted(set(m.values()) | {cfg["default_preset"]}))
assert len(set(keys.values())) == len(keys)
print("ok")
