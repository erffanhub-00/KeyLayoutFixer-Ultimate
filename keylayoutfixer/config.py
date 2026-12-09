"""Settings for KeyLayoutFixer.

Settings live in a JSON file (``config.json`` in the config directory).
A corrupt, oversized or missing file falls back to the defaults instead
of crashing; a corrupt/oversized file is backed up next to the original.

Privacy: history is OFF by default. It is only recorded when the user
explicitly sets ``"keep_history": true`` in ``config.json``. History is
stored as plaintext JSON (see history.py), so the config/data
directories are created ``0700`` and the files ``0600`` on POSIX.
"""

import json
import os
import sys
import tempfile
import warnings
from contextlib import contextmanager
from pathlib import Path

APP_NAME = "keylayoutfixer"

# Hard caps (resource-exhaustion / privacy bounds).
MAX_HISTORY_ITEMS = 1000
MAX_CONFIG_BYTES = 64 * 1024
MAX_HOTKEY_CHARS = 64

DEFAULT_CONFIG = {
    # pynput format: <ctrl>, <shift>, <alt>, <cmd> joined with "+".
    # The old AHK hotkeys (Ctrl+Shift+K / Ctrl+Shift+Z) are kept.
    "convert_hotkey": "<ctrl>+<shift>+k",
    "undo_hotkey": "<ctrl>+<shift>+z",
    # Off by default: converted text can be a password/secret and
    # history is plaintext. Explicit opt-in only.
    "keep_history": False,
    # 0 = record nothing. Values are clamped to 0..MAX_HISTORY_ITEMS.
    "max_history": 200,
}

# Env overrides (used by tests and by users who want a custom location).
CONFIG_DIR_ENV = "KEYLAYOUTFIXER_CONFIG_DIR"
DATA_DIR_ENV = "KEYLAYOUTFIXER_DATA_DIR"

# Old AHK-style hotkey prefixes, accepted for users migrating from the
# Windows-only version ("^+k" -> "<ctrl>+<shift>+k").
_AHK_PREFIXES = {"^": "<ctrl>", "+": "<shift>", "!": "<alt>", "#": "<cmd>"}

_MODIFIERS = {
    "<ctrl>", "<ctrl_l>", "<ctrl_r>",
    "<shift>", "<shift_l>", "<shift_r>",
    "<alt>", "<alt_l>", "<alt_r>", "<alt_gr>",
    "<cmd>", "<cmd_l>", "<cmd_r>",
}
# Canonical modifier family, for duplicate/reserved checks.
_MODIFIER_FAMILY = {
    "<ctrl>": "ctrl", "<ctrl_l>": "ctrl", "<ctrl_r>": "ctrl",
    "<shift>": "shift", "<shift_l>": "shift", "<shift_r>": "shift",
    "<alt>": "alt", "<alt_l>": "alt", "<alt_r>": "alt", "<alt_gr>": "alt",
    "<cmd>": "cmd", "<cmd_l>": "cmd", "<cmd_r>": "cmd",
}
_NAMED_KEYS = {
    "<space>", "<tab>", "<enter>", "<esc>", "<backspace>", "<delete>",
    "<insert>", "<home>", "<end>", "<page_up>", "<page_down>",
    "<up>", "<down>", "<left>", "<right>", "<caps_lock>", "<num_lock>",
    "<scroll_lock>", "<print_screen>", "<pause>", "<menu>",
} | {f"<f{index}>" for index in range(1, 25)}
_SINGLE_KEYS = set("abcdefghijklmnopqrstuvwxyz0123456789;,./[]\\-=`'")
# Single-modifier combos that would hijack everyday shortcuts
# (copy/paste/undo/save/quit/...). They are rejected; adding a second
# modifier (e.g. <ctrl>+<shift>+c) is fine.
_RESERVED_KEYS = set("acfnopqrstvwxyz")
_RESERVED_SINGLE = {"ctrl": _RESERVED_KEYS, "cmd": _RESERVED_KEYS, "alt": set()}


def get_config_dir():
    """Platform config directory (overridable with KEYLAYOUTFIXER_CONFIG_DIR)."""
    override = os.environ.get(CONFIG_DIR_ENV)
    if override:
        return Path(override)
    home = Path.home()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", home))
        return base / "KeyLayoutFixer"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "KeyLayoutFixer"
    base = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
    return base / APP_NAME


def get_data_dir():
    """Platform data directory (overridable with KEYLAYOUTFIXER_DATA_DIR)."""
    override = os.environ.get(DATA_DIR_ENV)
    if override:
        return Path(override)
    home = Path.home()
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", home))
        return base / "KeyLayoutFixer"
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "KeyLayoutFixer"
    base = Path(os.environ.get("XDG_DATA_HOME", home / ".local" / "share"))
    return base / APP_NAME


def ensure_private_dir(path, tighten_existing=True):
    """Create ``path`` (and parents); make the leaf ``0700`` on POSIX.

    Parent directories keep their normal mode (they may be shared,
    e.g. ``~/.local/share``). With ``tighten_existing`` an existing
    app-owned leaf directory is also chmodded ``0700``; callers with a
    user-chosen directory pass ``False`` so an existing shared
    directory is never re-permissioned. Best effort on Windows, where
    the per-user profile ACLs already restrict access.
    """
    path = Path(path)
    if path.parent != path:
        path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.mkdir(mode=0o700)
        created = True
    except FileExistsError:
        created = False
    if os.name == "posix" and (created or tighten_existing):
        try:
            path.chmod(0o700)
        except OSError:
            pass
    return path


@contextmanager
def atomic_write_text(path, encoding="utf-8"):
    """Yield a handle to a private temp file, then atomically replace.

    The temp file is created with ``tempfile.NamedTemporaryFile`` in
    the destination directory (unpredictable name, ``0600`` on POSIX),
    so a pre-planted symlink at a predictable ``*.tmp`` path is never
    followed. ``os.replace`` then swaps it over ``path`` itself, so a
    symlink at ``path`` is replaced rather than followed. The file is
    fsynced before the replace.
    """
    path = Path(path)
    ensure_private_dir(path.parent, tighten_existing=False)
    handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding=encoding,
        newline="",
        dir=str(path.parent),
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    )
    tmp = Path(handle.name)
    try:
        with handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        if os.name == "posix":
            try:
                tmp.chmod(0o600)
            except OSError:
                pass
        os.replace(tmp, path)
    except BaseException:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    if os.name == "posix":
        # Best-effort directory fsync so the rename itself is durable.
        try:
            dir_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        except OSError:
            pass


def read_capped_text(path, max_bytes):
    """Read a UTF-8 file, refusing anything larger than ``max_bytes``.

    Raises ``ValueError`` if the file is oversized or not UTF-8, and
    ``OSError`` for ordinary I/O problems.
    """
    with open(path, "rb") as handle:
        data = handle.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"{path} is larger than {max_bytes} bytes")
    return data.decode("utf-8")


def backup_corrupt(path):
    """Move a corrupt/oversized file aside as ``<name>.corrupt``."""
    backup = Path(path).with_suffix(".json.corrupt")
    try:
        os.replace(path, backup)
    except OSError:
        return None
    if os.name == "posix":
        try:
            backup.chmod(0o600)
        except OSError:
            pass
    return backup


def _valid_hotkey_parts(parts):
    """Validate split pynput parts; return normalized string or ""."""
    if len(parts) < 2:
        return ""
    modifiers, keys = [], []
    for part in parts:
        if part in _MODIFIERS:
            modifiers.append(part)
        elif part in _NAMED_KEYS or (len(part) == 1 and part in _SINGLE_KEYS):
            keys.append(part)
        else:
            return ""
    if len(keys) != 1 or not modifiers:
        return ""
    families = [_MODIFIER_FAMILY[modifier] for modifier in modifiers]
    if len(set(families)) != len(families):
        return ""  # duplicate modifier family
    if families == ["shift"]:
        return ""  # Shift+key is just typing; never hijack it globally
    if len(families) == 1 and keys[0] in _RESERVED_SINGLE.get(families[0], set()):
        return ""  # e.g. <ctrl>+c would hijack copy everywhere
    return "+".join(modifiers + keys)


def normalize_hotkey(hotkey):
    """Normalize a hotkey string to pynput ``<ctrl>+<shift>+k`` format.

    Accepts pynput format and the old AHK format (``^+k``, ``^!z``,
    ``#+k``). Returns the normalized string, lowercased, or ``""`` for
    anything invalid or unsafe: non-strings, a bare key with no
    modifier, Shift-only, a reserved single-modifier shortcut such as
    ``<ctrl>+c``, duplicate modifiers, or unknown key names.
    """
    if not isinstance(hotkey, str):
        return ""
    hotkey = hotkey.strip().lower()
    if not hotkey or len(hotkey) > MAX_HOTKEY_CHARS:
        return ""
    if "<" in hotkey or ">" in hotkey:
        parts = [part.strip() for part in hotkey.split("+")]
        if any(not part for part in parts):
            return ""
        return _valid_hotkey_parts(parts)
    modifiers = []
    index = 0
    while index < len(hotkey) and hotkey[index] in _AHK_PREFIXES:
        modifiers.append(_AHK_PREFIXES[hotkey[index]])
        index += 1
    key = hotkey[index:]
    if len(key) != 1:
        return ""
    return _valid_hotkey_parts(modifiers + [key])


def clamp_max_history(value):
    """Strictly validate a max-history value.

    Only a real ``int`` is accepted (``bool``/``str``/``float`` fall
    back to the default); the result is clamped to
    ``0..MAX_HISTORY_ITEMS`` where 0 means "record nothing".
    """
    if isinstance(value, bool) or not isinstance(value, int):
        return DEFAULT_CONFIG["max_history"]
    return min(MAX_HISTORY_ITEMS, max(0, value))


def sanitize_config(stored):
    """Build a safe config from untrusted ``stored`` data.

    Unknown keys are ignored, every known key is type-checked, and
    invalid values fall back to the defaults (with a warning) instead
    of being coerced -- ``"keep_history": "false"`` must never become
    ``True``. An explicit valid value (including ``keep_history:
    true``) is respected exactly.
    """
    config = dict(DEFAULT_CONFIG)
    if not isinstance(stored, dict):
        if stored is not None:
            warnings.warn("KeyLayoutFixer config is not an object; using defaults",
                          UserWarning, stacklevel=3)
        return config
    for key in ("convert_hotkey", "undo_hotkey"):
        if key in stored:
            normalized = normalize_hotkey(stored[key])
            if normalized:
                config[key] = normalized
            else:
                warnings.warn(
                    f"invalid {key} in config; using {config[key]}",
                    UserWarning, stacklevel=3,
                )
    if config["convert_hotkey"] == config["undo_hotkey"]:
        warnings.warn("convert and undo hotkeys are identical; resetting undo",
                      UserWarning, stacklevel=3)
        config["undo_hotkey"] = DEFAULT_CONFIG["undo_hotkey"]
        if config["convert_hotkey"] == config["undo_hotkey"]:
            config["convert_hotkey"] = DEFAULT_CONFIG["convert_hotkey"]
    if "keep_history" in stored:
        if isinstance(stored["keep_history"], bool):
            config["keep_history"] = stored["keep_history"]
        else:
            warnings.warn("keep_history must be true or false; using false",
                          UserWarning, stacklevel=3)
    if "max_history" in stored:
        if isinstance(stored["max_history"], bool) or not isinstance(
            stored["max_history"], int
        ):
            warnings.warn("max_history must be an integer; using default",
                          UserWarning, stacklevel=3)
        config["max_history"] = clamp_max_history(stored["max_history"])
    return config


def config_path():
    return get_config_dir() / "config.json"


def load_config():
    """Load settings, falling back to defaults on any problem."""
    path = config_path()
    if not path.exists():
        return dict(DEFAULT_CONFIG)
    try:
        stored = json.loads(read_capped_text(path, MAX_CONFIG_BYTES))
    except (OSError, ValueError):
        backup_corrupt(path)
        return dict(DEFAULT_CONFIG)
    return sanitize_config(stored)


def save_config(config):
    """Save settings atomically (private temp file + rename).

    The config is sanitized first, so an invalid value can never be
    persisted; valid explicit values are kept as-is.
    """
    path = config_path()
    ensure_private_dir(path.parent)
    safe = sanitize_config(config)
    with atomic_write_text(path) as handle:
        handle.write(json.dumps(safe, indent=2, ensure_ascii=False))
    return path
