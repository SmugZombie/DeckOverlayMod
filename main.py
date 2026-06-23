import json
import os
import pwd
import shutil
import traceback
from pathlib import Path
from typing import Dict, Any, List, Optional

# Decky backend for Overlay Editor.
# v0.1.3: aggressively catches backend errors so the plugin panel can load,
# and uses /home/deck by default instead of root's home when possible.

PLUGIN_DIR = Path(os.environ.get("DECKY_PLUGIN_DIR", Path(__file__).resolve().parent))
PLUGIN_LOG = PLUGIN_DIR / "overlay-editor-backend.log"


def _detect_deck_home() -> Path:
    # Decky backends may run with a HOME that is not /home/deck on some setups.
    # MangoHud configs need to live where games launched by the deck user can read them.
    env_home = os.environ.get("HOME")
    candidates = []
    if env_home:
        candidates.append(Path(env_home))
    try:
        candidates.append(Path(pwd.getpwnam("deck").pw_dir))
    except Exception:
        pass
    candidates.append(Path("/home/deck"))

    for candidate in candidates:
        try:
            if str(candidate) and candidate.exists() and candidate.is_dir():
                # Prefer /home/deck when present.
                if candidate.name == "deck":
                    return candidate
        except Exception:
            continue

    for candidate in candidates:
        try:
            if str(candidate):
                return candidate
        except Exception:
            pass
    return Path(os.path.expanduser("~"))


HOME = _detect_deck_home()
STATE_DIR = HOME / ".config" / "decky-overlay-editor"
MANGOHUD_DIR = HOME / ".config" / "MangoHud"
PROFILE_PATH = STATE_DIR / "profile.json"
MANGOHUD_CONFIG_PATH = MANGOHUD_DIR / "DeckyOverlayEditor.conf"
MANGOHUD_DEFAULT_PATH = MANGOHUD_DIR / "MangoHud.conf"

STAT_OPTIONS: Dict[str, Dict[str, Any]] = {
    "fps": {"label": "FPS", "lines": ["fps"]},
    "fps_limit": {"label": "FPS limit", "lines": ["fps_limit"]},
    "frametime": {"label": "Frame time graph", "lines": ["frametime", "frame_timing=1"]},
    "gpu_stats": {"label": "GPU load / clocks", "lines": ["gpu_stats"]},
    "gpu_temp": {"label": "GPU temperature", "lines": ["gpu_temp"]},
    "gpu_power": {"label": "GPU power", "lines": ["gpu_power"]},
    "cpu_stats": {"label": "CPU load / clocks", "lines": ["cpu_stats"]},
    "cpu_temp": {"label": "CPU temperature", "lines": ["cpu_temp"]},
    "cpu_power": {"label": "CPU power", "lines": ["cpu_power"]},
    "ram": {"label": "RAM", "lines": ["ram"]},
    "vram": {"label": "VRAM", "lines": ["vram"]},
    "battery": {"label": "Battery", "lines": ["battery", "battery_watt"]},
    "fan": {"label": "Steam Deck fan", "lines": ["fan"]},
    "engine_version": {"label": "Graphics API / engine", "lines": ["engine_version"]},
    "wine": {"label": "Wine / Proton", "lines": ["wine"]},
    "gamemode": {"label": "GameMode status", "lines": ["gamemode"]},
    "time": {"label": "Clock", "lines": ["time"]},
    "arch": {"label": "Architecture", "lines": ["arch"]},
    "resolution": {"label": "Resolution", "lines": ["resolution"]},
    "exec_name": {"label": "Executable name", "lines": ["exec_name"]},
}

DEFAULT_PROFILE: Dict[str, Any] = {
    "enabled": True,
    "layout": "horizontal",
    "position": "top-left",
    "font_size": 18,
    "background_alpha": 0.55,
    "selected": [
        "fps", "frametime", "gpu_stats", "gpu_temp", "gpu_power",
        "cpu_stats", "cpu_temp", "ram", "vram", "battery", "time"
    ],
}

LAST_ERROR: Optional[str] = None


def log_error(context: str, exc: BaseException) -> str:
    global LAST_ERROR
    text = f"[{context}] {type(exc).__name__}: {exc}\n{traceback.format_exc()}"
    LAST_ERROR = text
    try:
        PLUGIN_LOG.write_text(text)
    except Exception:
        pass
    return text


def ensure_dirs() -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    MANGOHUD_DIR.mkdir(parents=True, exist_ok=True)


def clean_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    clean = dict(DEFAULT_PROFILE)
    if isinstance(profile, dict):
        clean.update(profile)

    selected = clean.get("selected", [])
    if not isinstance(selected, list):
        selected = []
    clean["selected"] = [s for s in selected if isinstance(s, str) and s in STAT_OPTIONS]

    try:
        clean["font_size"] = max(10, min(32, int(float(clean.get("font_size", 18)))))
    except Exception:
        clean["font_size"] = DEFAULT_PROFILE["font_size"]

    try:
        clean["background_alpha"] = max(0.0, min(1.0, float(clean.get("background_alpha", 0.55))))
    except Exception:
        clean["background_alpha"] = DEFAULT_PROFILE["background_alpha"]

    clean["enabled"] = bool(clean.get("enabled", True))
    if clean.get("layout") not in ("horizontal", "vertical"):
        clean["layout"] = DEFAULT_PROFILE["layout"]
    if clean.get("position") not in (
        "top-left", "top-center", "top-right", "middle-left", "middle-right",
        "bottom-left", "bottom-center", "bottom-right"
    ):
        clean["position"] = DEFAULT_PROFILE["position"]
    return clean


def load_profile() -> Dict[str, Any]:
    ensure_dirs()
    if PROFILE_PATH.exists():
        try:
            return clean_profile(json.loads(PROFILE_PATH.read_text()))
        except Exception as exc:
            log_error("load_profile", exc)
            try:
                backup = PROFILE_PATH.with_suffix(".broken.json")
                shutil.copyfile(PROFILE_PATH, backup)
            except Exception:
                pass
    profile = clean_profile(DEFAULT_PROFILE)
    save_profile(profile)
    return profile


def save_profile(profile: Dict[str, Any]) -> None:
    ensure_dirs()
    clean = clean_profile(profile)
    PROFILE_PATH.write_text(json.dumps(clean, indent=2))


def build_mangohud_config(profile: Dict[str, Any]) -> str:
    profile = clean_profile(profile)
    selected: List[str] = profile.get("selected", [])
    lines: List[str] = [
        "# Generated by Decky Overlay Editor. Manual edits may be overwritten.",
        "# Launch option:",
        "# MANGOHUD=1 MANGOHUD_CONFIGFILE=$HOME/.config/MangoHud/DeckyOverlayEditor.conf %command%",
        "legacy_layout=0",
        f"font_size={profile['font_size']}",
        f"background_alpha={profile['background_alpha']:.2f}",
        f"position={profile['position']}",
    ]

    if profile.get("layout") == "horizontal":
        lines.append("horizontal")
    else:
        lines.append("table_columns=1")

    if not profile.get("enabled", True):
        lines.append("no_display")

    lines.append("")
    for idx, stat_key in enumerate(selected):
        if idx > 0:
            lines.append("")
        lines.extend(STAT_OPTIONS[stat_key]["lines"])

    lines.append("")
    return "\n".join(lines)


def write_config(profile: Dict[str, Any]) -> Dict[str, Any]:
    ensure_dirs()
    config = build_mangohud_config(profile)
    MANGOHUD_CONFIG_PATH.write_text(config)
    return {
        "ok": True,
        "home": str(HOME),
        "path": str(MANGOHUD_CONFIG_PATH),
        "launch_option": "MANGOHUD=1 MANGOHUD_CONFIGFILE=$HOME/.config/MangoHud/DeckyOverlayEditor.conf %command%",
        "config": config,
        "last_error": LAST_ERROR,
        "log_path": str(PLUGIN_LOG),
    }


def safe_result(fn_name: str, fn):
    try:
        return fn()
    except Exception as exc:
        error = log_error(fn_name, exc)
        return {
            "ok": False,
            "error": error,
            "home": str(HOME),
            "config_path": str(MANGOHUD_CONFIG_PATH),
            "log_path": str(PLUGIN_LOG),
        }


class Plugin:
    async def _main(self, **kwargs):
        # Never let _main crash the plugin panel. Any issue is logged and returned by get_state.
        def run():
            profile = load_profile()
            return write_config(profile)
        safe_result("_main", run)

    async def _unload(self, **kwargs):
        pass

    async def get_state(self, **kwargs):
        def run():
            profile = load_profile()
            result = write_config(profile)
            return {
                "profile": profile,
                "stats": [{"key": k, "label": v["label"]} for k, v in STAT_OPTIONS.items()],
                "config_path": str(MANGOHUD_CONFIG_PATH),
                "launch_option": result["launch_option"],
                "note": "This edits a custom MangoHud config. Steam's built-in overlay presets are private/unstable and may ignore user MangoHud configs in Gaming Mode.",
                "last_error": LAST_ERROR,
                "log_path": str(PLUGIN_LOG),
                "home": str(HOME),
            }
        return safe_result("get_state", run)

    async def save_profile(self, profile: Optional[Dict[str, Any]] = None, **kwargs):
        # Decky Loader may send the profile dict as flat kwargs (one key per field) rather
        # than as a single named "profile" argument, depending on the loader version.
        if profile is None:
            profile = dict(kwargs)
        captured = profile
        return safe_result("save_profile", lambda: (save_profile(captured), write_config(load_profile()))[1])

    async def reset_profile(self, **kwargs):
        return safe_result("reset_profile", lambda: (save_profile(DEFAULT_PROFILE), write_config(DEFAULT_PROFILE))[1])

    async def get_config_text(self, **kwargs):
        return safe_result("get_config_text", lambda: write_config(load_profile()))

    async def install_as_default_mangohud_config(self, **kwargs):
        def run():
            profile = load_profile()
            result = write_config(profile)
            if MANGOHUD_DEFAULT_PATH.exists():
                backup = MANGOHUD_DEFAULT_PATH.with_suffix(".conf.bak")
                shutil.copyfile(MANGOHUD_DEFAULT_PATH, backup)
            shutil.copyfile(MANGOHUD_CONFIG_PATH, MANGOHUD_DEFAULT_PATH)
            result["default_path"] = str(MANGOHUD_DEFAULT_PATH)
            return result
        return safe_result("install_as_default_mangohud_config", run)
