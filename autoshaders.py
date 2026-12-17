"""Switch ReShade preset from the map name shown on screen (OCR only, no game memory access)."""
import ctypes
import warnings
import json
import logging
import re
import sys
import time
import unicodedata
from pathlib import Path

warnings.filterwarnings("ignore", category=UserWarning)  # torch quantization noise from easyocr
CONFIG = Path(__file__).with_name("config.json")
log = logging.getLogger("autoshaders")
user32 = ctypes.windll.user32
KEYEVENTF_KEYUP = 2
VK_CONTROL, VK_SHIFT = 0x11, 0x10


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9 ]+", " ", s.upper()).strip()


def match(text, maps, threshold):
    """Best preset for OCR text, or None. Longest alias wins ties (ORMOND LAKE > ORMOND)."""
    from rapidfuzz import fuzz
    text = norm(text)
    hits = [(fuzz.partial_ratio(norm(a), text), len(a), p) for a, p in maps.items()]
    hits = [h for h in hits if h[0] >= threshold]
    return max(hits)[2] if hits else None


def hotkeys(presets):
    """One ReShade shortcut per preset: F13-F24, then Ctrl+F13-F24, then Shift+F13-F24.
    ReShade key format: vk,ctrl,shift,alt."""
    slots = [(vk, c, s, 0) for c, s in ((0, 0), (1, 0), (0, 1)) for vk in range(0x7C, 0x88)]
    if len(presets) > len(slots):
        sys.exit(f"Too many presets ({len(presets)} > {len(slots)})")
    return dict(zip(presets, slots))


def ini_settings(keys, default):
    return {
        "PresetPath": ".\\" + default,
        "PresetShortcutKeys": ",".join(str(n) for k in keys.values() for n in k),
        "PresetShortcutPaths": ",".join(".\\" + p for p in keys),
    }


def has_shortcuts(ini, settings):
    lines = set(ini.read_text(encoding="utf-8").splitlines())
    return all(f"{k}={settings[k]}" in lines for k in ("PresetShortcutKeys", "PresetShortcutPaths"))


def prepare_reshade_ini(ini, settings):
    """Install shortcuts + start on the default preset. Game must be closed (ReShade reads this at startup)."""
    text = ini.read_text(encoding="utf-8")
    out = text
    for k, v in settings.items():
        out = re.sub(rf"^{k}=.*$", lambda m: f"{k}={v}", out, flags=re.M)
    if out != text:
        bak = ini.with_suffix(".ini.bak")
        if not bak.exists():
            bak.write_text(text, encoding="utf-8")
        ini.write_text(out, encoding="utf-8")


def press(vk, ctrl, shift, alt):
    mods = [m for m, on in ((VK_CONTROL, ctrl), (VK_SHIFT, shift)) if on]
    for m in mods:
        user32.keybd_event(m, 0, 0, 0)
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.08)  # hold across a few frames so ReShade sees it
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)
    for m in reversed(mods):
        user32.keybd_event(m, 0, KEYEVENTF_KEYUP, 0)


def game_pid(names):
    import psutil
    return next((p.pid for p in psutil.process_iter(["name"]) if p.info["name"] in names), None)


def foreground_pid():
    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
    return pid.value


def main():
    logging.basicConfig(format="%(asctime)s  %(message)s", datefmt="%H:%M:%S", level=logging.INFO)
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    reshade = next((Path(d) for d in cfg["reshade_dirs"] if (Path(d) / "ReShade.ini").exists()), None)
    if not reshade:
        log.error("ReShade.ini introuvable. Ajoute le dossier du jeu dans reshade_dirs (config.json).")
        sys.exit(1)
    log.info("ReShade : %s", reshade)
    ini = reshade / "ReShade.ini"
    default = cfg["default_preset"]
    presets = sorted(set(cfg["maps"].values()) | {default})
    missing = [p for p in presets if not (reshade / p).exists()]
    if missing:
        log.error("Presets introuvables dans %s : %s", reshade, missing)
        sys.exit(1)
    keys = hotkeys(presets)
    settings = ini_settings(keys, default)

    log.info("Chargement de l'OCR...")
    import cv2, mss, numpy as np, easyocr, torch
    torch.set_num_threads(cfg.get("ocr_threads", 2))  # keep OCR from eating game CPU
    reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    r = cfg["capture"]
    running, current, cooldown_until, status = None, None, 0.0, None

    def say(msg):  # log state changes only, not every scan
        nonlocal status
        if msg != status:
            log.info(msg)
            status = msg

    with mss.MSS() as sct:
        mon = sct.monitors[cfg.get("monitor", 1)]
        box = {"left": mon["left"] + int(mon["width"] * r["left"]), "top": mon["top"] + int(mon["height"] * r["top"]),
               "width": int(mon["width"] * r["width"]), "height": int(mon["height"] * r["height"])}
        while True:
            try:
                pid = game_pid(cfg["processes"])
                if not pid:
                    if running is not False:
                        prepare_reshade_ini(ini, settings)
                        say(f"Jeu fermé. ReShade.ini prêt (démarrage sur {default}). En attente du jeu...")
                        running, current = False, default
                    time.sleep(5)
                    continue
                if not running:
                    log.info("Jeu détecté (pid %s).", pid)
                    running = True  # current stays None if we started mid-game -> default applied once focused
                if not has_shortcuts(ini, settings):
                    say("ERREUR : raccourcis ReShade pas installés. Ferme le jeu (le script les installe), puis relance-le.")
                    time.sleep(5)
                    continue
                if foreground_pid() != pid:
                    say("Jeu en arrière-plan, pause.")
                    time.sleep(1)
                    continue
                if current is None:
                    press(*keys[default])
                    current = default
                    log.info("Shader appliqué : %s", default)
                if time.time() < cooldown_until:
                    say(f"Map trouvée, pause de {cfg['cooldown_s']} s.")
                    time.sleep(1)
                    continue
                say("Recherche de la map...")

                g = cv2.cvtColor(np.array(sct.grab(box)), cv2.COLOR_BGRA2GRAY)
                if not 0.003 < (g > 200).mean() < 0.15:  # no white caption on screen
                    time.sleep(cfg["scan_interval_s"])
                    continue
                g = cv2.resize(g, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
                text = " ".join(t for _, t, conf in reader.readtext(g) if conf >= cfg["min_ocr_conf"])
                if len(norm(text).replace(" ", "")) < 6:  # junk, not a caption
                    time.sleep(cfg["scan_interval_s"])
                    continue

                preset = match(text, cfg["maps"], cfg["threshold"])
                if preset:
                    log.info("Map trouvée : %r -> %s", text, preset)
                    cooldown_until = time.time() + cfg["cooldown_s"]
                else:
                    log.info("Aucune map reconnue dans %r -> %s", text, default)
                    preset = default
                if preset != current:
                    press(*keys[preset])
                    current = preset
                    log.info("Shader appliqué : %s", preset)
                time.sleep(cfg["scan_interval_s"])
            except Exception:
                log.exception("Erreur, nouvel essai dans 5 s")
                time.sleep(5)


if __name__ == "__main__":
    main()
