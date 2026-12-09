"""Tray mode: a small tray icon plus a global hotkey.

Select text anywhere, press the convert hotkey (default Ctrl+Shift+K)
and the selection is replaced with the converted text. Ctrl+Shift+Z
undoes the last conversion. All heavy dependencies (pystray, pynput,
pyperclip, Pillow) are imported lazily, so the terminal tool works
without them.

Honest limits (also in the README):

* The tray only handles text. If the clipboard holds an image or files
  when you convert, that non-text content is replaced by the converted
  text and cannot be restored by undo (undo restores the previous
  *text* only).
* On Linux the tray icon needs a system tray (AppIndicator); in
  environments without one the icon may not appear, and pyperclip
  needs xclip, xsel or wl-copy installed. The hotkeys still work
  without a visible icon.
* This module is not covered by the automated tests: it needs a real
  desktop. It must be tested by hand on Windows/macOS/Linux.
"""

import sys
import time

from .config import clamp_max_history, load_config, normalize_hotkey
from .convert import convert_text
from .history import History

# Refuse to convert absurd clipboard payloads (also bounds history).
MAX_CLIPBOARD_CHARS = 100_000


def _modifier_key():
    """Copy/paste modifier: Cmd on macOS, Ctrl everywhere else."""
    from pynput.keyboard import Key

    return Key.cmd if sys.platform == "darwin" else Key.ctrl


def create_icon_image():
    """Build a 64x64 tray icon with Pillow (no asset file needed)."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise ImportError("Pillow is required for tray mode") from exc
    size = 64
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([2, 2, size - 2, size - 2], radius=14, fill=(13, 148, 136, 255))
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 34)
    except (OSError, IOError):
        font = ImageFont.load_default()
    draw.text((size / 2, size / 2 - 2), "K", font=font, fill=(255, 255, 255, 255),
              anchor="mm")
    return image


class TrayApp:
    """Tray icon + global hotkeys. Keeps the last conversion for undo."""

    def __init__(self, config=None):
        self.config = load_config() if config is None else config
        self.paused = False
        self.last = None  # (original, converted) of the last conversion
        # Strict even for a hand-built config dict: only a real True
        # enables plaintext history; the cap is clamped (0 = nothing).
        keep_history = self.config.get("keep_history") is True
        max_history = clamp_max_history(self.config.get("max_history", 200))
        self.history = History(max_items=max_history) if keep_history else None

    def _press_copy(self):
        """Simulate Ctrl+C (Cmd+C on macOS) to copy the current selection."""
        from pynput.keyboard import Controller

        keyboard = Controller()
        modifier = _modifier_key()
        keyboard.press(modifier)
        keyboard.press("c")
        keyboard.release("c")
        keyboard.release(modifier)

    def _paste(self):
        """Simulate Ctrl+V (Cmd+V on macOS) with pynput (imported lazily)."""
        from pynput.keyboard import Controller

        keyboard = Controller()
        modifier = _modifier_key()
        keyboard.press(modifier)
        keyboard.press("v")
        keyboard.release("v")
        keyboard.release(modifier)

    def _read_selection(self, pyperclip):
        """Read the copied selection, watching for clipboard changes.

        Polls briefly for the copy to land, then requires the value
        to stay stable: if another app/user changes the clipboard
        while we wait, returns None so the caller aborts instead of
        converting (and recording) somebody else's text. pyperclip
        exposes no portable clipboard-ownership/sequence API, so a
        change that lands before the first non-empty sample cannot
        be distinguished from the selection itself -- that residual
        race is inherent to the clipboard approach.
        """
        text = ""
        for _ in range(15):
            try:
                current = pyperclip.paste()
            except Exception:
                return None
            if current and text and current != text:
                return None  # changed under us: abort
            if current:
                text = current
                break
            time.sleep(0.01)
        if not text:
            return ""
        # Stability check before we trust/convert/record it.
        time.sleep(0.05)
        try:
            if pyperclip.paste() != text:
                return None
        except Exception:
            return None
        return text

    def convert_clipboard(self):
        """Copy the current selection, convert it, paste it back over it.

        The selection must be copied first: without this step the hotkey
        would convert whatever stale text happens to be in the clipboard,
        not the text the user just selected. The clipboard is cleared
        before copying so an empty selection is detectable (nothing new
        copied). On every no-op/failure path the previous clipboard
        text is restored and nothing is recorded in history.
        """
        if self.paused:
            return
        import pyperclip

        try:
            previous = pyperclip.paste()
        except Exception:
            previous = ""
        if not isinstance(previous, str):
            previous = ""
        try:
            pyperclip.copy("")
        except Exception:
            return  # clipboard untouched; nothing to restore
        try:
            self._press_copy()
        except Exception:
            self._restore_clipboard(previous)
            return
        text = self._read_selection(pyperclip)
        if not text or not text.strip() or len(text) > MAX_CLIPBOARD_CHARS:
            # No selection, clipboard changed under us, or oversized:
            # put the clipboard back as it was, record nothing.
            self._restore_clipboard(previous)
            return
        converted = convert_text(text)
        if converted == text:
            self._restore_clipboard(previous)
            return
        try:
            pyperclip.copy(converted)
        except Exception:
            self._restore_clipboard(previous)
            return
        time.sleep(0.08)
        try:
            if pyperclip.paste() != converted:
                # Clipboard changed before paste: do not paste into
                # whatever is focused now, do not record.
                self._restore_clipboard(previous)
                return
        except Exception:
            self._restore_clipboard(previous)
            return
        try:
            self._paste()
        except Exception:
            self._restore_clipboard(previous)
            return
        self.last = (text, converted)
        if self.history is not None:
            from .convert import detect_source

            source = detect_source(text)
            try:
                self.history.add(
                    text, converted, "enToFa" if source == "en" else "faToEn"
                )
            except Exception:
                pass  # a history write must never break the tray

    @staticmethod
    def _restore_clipboard(text):
        import pyperclip

        try:
            pyperclip.copy(text)
        except Exception:
            pass

    def undo_last(self):
        """Restore the original text, but only if the clipboard still
        holds the converted text (so we never clobber new content)."""
        if self.last is None:
            return
        import pyperclip

        try:
            current = pyperclip.paste()
        except Exception:
            return
        if current != self.last[1]:
            return
        original, converted = self.last
        try:
            pyperclip.copy(original)
        except Exception:
            return
        time.sleep(0.08)
        try:
            self._paste()
        except Exception:
            # Put the converted text back so undo can be retried and
            # the clipboard is left as it was before the attempt.
            self._restore_clipboard(converted)
            return
        self.last = None

    def toggle_paused(self):
        self.paused = not self.paused


def run_tray(config=None):
    """Start the tray icon and global hotkeys. Blocks until Quit."""
    try:
        import pyperclip
        import pystray
        from pynput import keyboard as pynput_keyboard
    except ImportError as exc:
        raise RuntimeError(
            "tray mode needs pystray, pynput and pyperclip: "
            'pip install "keylayoutfixer[tray]"'
        ) from exc
    except Exception as exc:
        # Importing the tray backends can fail for other reasons too:
        # on Linux pystray connects to the X display at import time,
        # so a missing DISPLAY raises DisplayNameError, not
        # ImportError. Report it clearly instead of a traceback.
        raise RuntimeError(
            "tray mode cannot start here "
            f"(no desktop/display available: {exc})"
        ) from exc

    app = TrayApp(config)

    convert_hotkey = normalize_hotkey(app.config.get("convert_hotkey"))
    undo_hotkey = normalize_hotkey(app.config.get("undo_hotkey"))
    if not convert_hotkey or not undo_hotkey:
        raise RuntimeError(
            "invalid hotkey in config: hotkeys need at least one "
            "modifier (e.g. <ctrl>+<shift>+k) and must not hijack a "
            "standard shortcut such as <ctrl>+c"
        )
    if convert_hotkey == undo_hotkey:
        raise RuntimeError("convert and undo hotkeys must be different")

    # Fail fast if the clipboard does not work here (on Linux pyperclip
    # needs xclip, xsel or wl-copy). Better a clear error now than a
    # silent tray icon later.
    try:
        pyperclip.paste()
    except Exception as exc:
        raise RuntimeError(
            "clipboard is not available: on Linux install xclip, xsel "
            f"or wl-copy ({exc})"
        ) from exc

    menu = pystray.Menu(
        pystray.MenuItem("Convert clipboard", lambda: app.convert_clipboard()),
        pystray.MenuItem("Undo", lambda: app.undo_last()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(
            "Paused", lambda: app.toggle_paused(), checked=lambda item: app.paused
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit", lambda icon: icon.stop()),
    )
    icon = pystray.Icon(
        "KeyLayoutFixer", create_icon_image(), "KeyLayout Fixer", menu
    )

    try:
        hotkeys = pynput_keyboard.GlobalHotKeys(
            {
                convert_hotkey: app.convert_clipboard,
                undo_hotkey: app.undo_last,
            }
        )
        hotkeys.start()
    except Exception as exc:
        raise RuntimeError(f"could not register global hotkeys: {exc}") from exc
    try:
        icon.run()
    finally:
        hotkeys.stop()
