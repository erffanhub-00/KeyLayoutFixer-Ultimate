"""Conversion history: JSON storage, search, CSV export.

History is a plain JSON array of ``{"time", "original", "converted",
"dir"}`` objects, newest last in the file. It is PLAINTEXT: anyone
who can read the file can read every recorded conversion, which is
why recording is off by default (see config.py) and the data
directory/file are created ``0700``/``0600`` on POSIX.

Writes are atomic (unpredictable private temp file + rename, so a
pre-planted symlink is never followed). A corrupt or oversized file
is backed up as ``history.json.corrupt`` and replaced with an empty
history instead of crashing. ``max_items=0`` means record nothing;
values above the hard cap are clamped.
"""

import csv
import json
import re
from datetime import datetime
from pathlib import Path

from .config import (
    atomic_write_text,
    backup_corrupt,
    clamp_max_history,
    ensure_private_dir,
    get_data_dir,
    read_capped_text,
)

FILENAME = "history.json"

# Bounds that keep a hostile/corrupt history file (or one huge
# conversion) from exhausting memory or disk. With at most
# MAX_HISTORY_ITEMS entries of MAX_ENTRY_CHARS each, a legitimate
# file stays well under MAX_HISTORY_BYTES.
MAX_ENTRY_CHARS = 2000
MAX_HISTORY_BYTES = 16 * 1024 * 1024
_DIRECTIONS = {"enToFa", "faToEn"}
_FORMULA_PREFIX = re.compile(r"^[\s]*[=+\-@]")


def sanitize_csv_cell(value):
    """Neutralize spreadsheet formula/DDE injection in one CSV cell.

    A cell whose first non-whitespace character is ``=``, ``+``,
    ``-`` or ``@`` (or that starts with a tab/CR, which some
    spreadsheets strip before evaluating) is prefixed with a single
    quote so Excel/Sheets treat it as text.
    """
    if not isinstance(value, str):
        return value
    if value[:1] in ("\t", "\r") or _FORMULA_PREFIX.match(value):
        return "'" + value
    return value


class History:
    def __init__(self, path=None, max_items=200):
        self._default_path = path is None
        self.path = Path(path) if path is not None else get_data_dir() / FILENAME
        # Strict: bool/str/float fall back to the default, ints are
        # clamped to 0..MAX_HISTORY_ITEMS (0 = record nothing).
        self.max_items = clamp_max_history(max_items)
        self.items = self._load()

    def _load(self):
        if self.max_items == 0 or not self.path.exists():
            return []
        try:
            data = json.loads(read_capped_text(self.path, MAX_HISTORY_BYTES))
        except (OSError, ValueError):
            backup_corrupt(self.path)
            return []
        if not isinstance(data, list):
            return []
        items = []
        for entry in data:
            if not isinstance(entry, dict):
                continue
            original = entry.get("original")
            if not isinstance(original, str) or not original:
                continue
            converted = entry.get("converted")
            time_value = entry.get("time")
            direction = entry.get("dir")
            items.append(
                {
                    "time": time_value[:64] if isinstance(time_value, str) else "",
                    "original": original[:MAX_ENTRY_CHARS],
                    "converted": (
                        converted[:MAX_ENTRY_CHARS]
                        if isinstance(converted, str)
                        else ""
                    ),
                    "dir": direction if direction in _DIRECTIONS else "",
                }
            )
        return items[-self.max_items :]

    def _save(self):
        if self._default_path:
            ensure_private_dir(self.path.parent)
        with atomic_write_text(self.path) as handle:
            handle.write(json.dumps(self.items, indent=2, ensure_ascii=False))

    def add(self, original, converted, direction):
        """Record one conversion. Returns the stored entry or None.

        With ``max_items=0`` nothing is recorded and no file is
        created. Stored text is capped at ``MAX_ENTRY_CHARS`` (the
        conversion itself is unaffected).
        """
        if self.max_items == 0:
            return None
        if not isinstance(original, str) or not original:
            return None
        entry = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "original": original[:MAX_ENTRY_CHARS],
            "converted": (
                converted[:MAX_ENTRY_CHARS] if isinstance(converted, str) else ""
            ),
            "dir": direction if direction in _DIRECTIONS else "",
        }
        self.items.append(entry)
        if len(self.items) > self.max_items:
            del self.items[: len(self.items) - self.max_items]
        self._save()
        return entry

    def list(self, newest_first=True):
        """All entries, newest first by default."""
        items = list(self.items)
        if newest_first:
            items.reverse()
        return items

    def search(self, query):
        """Case-insensitive substring search over original/converted text."""
        query = (query or "").strip().lower()
        if not query:
            return self.list()
        return [
            item
            for item in self.list()
            if query in item["original"].lower()
            or query in item["converted"].lower()
        ]

    def clear(self):
        self.items = []
        self._save()

    def export_csv(self, path):
        """Export history to CSV (UTF-8 with BOM, so Excel opens it).

        Every string cell is formula-sanitized, and the file is
        written atomically via a private temp file (a symlink at the
        destination is replaced, never followed).
        """
        path = Path(path)
        with atomic_write_text(path, encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Index", "Time", "Original", "Converted", "Direction"])
            for index, item in enumerate(self.items, start=1):
                label = (
                    "English to Persian"
                    if item["dir"] == "enToFa"
                    else "Persian to English"
                )
                writer.writerow(
                    [
                        index,
                        sanitize_csv_cell(item["time"]),
                        sanitize_csv_cell(item["original"]),
                        sanitize_csv_cell(item["converted"]),
                        sanitize_csv_cell(label),
                    ]
                )
        return path
