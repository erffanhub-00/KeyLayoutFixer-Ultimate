"""Tests for settings: defaults, corrupt files, hotkey normalization."""

from keylayoutfixer.config import (
    DEFAULT_CONFIG,
    get_config_dir,
    get_data_dir,
    load_config,
    normalize_hotkey,
    save_config,
)


def test_defaults_when_no_file(monkeypatch, tmp_path):
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(tmp_path / "config"))
    config = load_config()
    assert config == DEFAULT_CONFIG


def test_save_and_load_round_trip(monkeypatch, tmp_path):
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(tmp_path / "config"))
    config = load_config()
    config["convert_hotkey"] = "<ctrl>+<alt>+k"
    config["keep_history"] = False
    save_config(config)
    assert load_config() == config


def test_corrupt_config_falls_back_to_defaults(monkeypatch, tmp_path):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "config.json").write_text("{broken", encoding="utf-8")
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(config_dir))
    assert load_config() == DEFAULT_CONFIG
    assert (config_dir / "config.json.corrupt").exists()


def test_unknown_keys_are_ignored(monkeypatch, tmp_path):
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    (config_dir / "config.json").write_text(
        '{"convert_hotkey": "<ctrl>+<shift>+j", "bogus": 1}', encoding="utf-8"
    )
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(config_dir))
    config = load_config()
    assert config["convert_hotkey"] == "<ctrl>+<shift>+j"
    assert "bogus" not in config


def test_normalize_hotkey_pynput_format():
    assert normalize_hotkey("<ctrl>+<shift>+k") == "<ctrl>+<shift>+k"
    assert normalize_hotkey("<Ctrl>+<Shift>+K") == "<ctrl>+<shift>+k"


def test_normalize_hotkey_old_ahk_format():
    # Users migrating from the AHK version know ^+k / ^+z.
    assert normalize_hotkey("^+k") == "<ctrl>+<shift>+k"
    assert normalize_hotkey("^+z") == "<ctrl>+<shift>+z"
    assert normalize_hotkey("^!z") == "<ctrl>+<alt>+z"
    assert normalize_hotkey("#+k") == "<cmd>+<shift>+k"
    assert normalize_hotkey("") == ""


def test_env_overrides_for_dirs(monkeypatch, tmp_path):
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(tmp_path / "cfg"))
    monkeypatch.setenv("KEYLAYOUTFIXER_DATA_DIR", str(tmp_path / "data"))
    assert get_config_dir() == tmp_path / "cfg"
    assert get_data_dir() == tmp_path / "data"


def _write_config(monkeypatch, tmp_path, text):
    config_dir = tmp_path / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "config.json").write_text(text, encoding="utf-8")
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(config_dir))
    return config_dir


def test_history_off_by_default_explicit_opt_in_respected(monkeypatch, tmp_path):
    assert DEFAULT_CONFIG["keep_history"] is False
    _write_config(monkeypatch, tmp_path, '{"keep_history": true}')
    assert load_config()["keep_history"] is True
    _write_config(monkeypatch, tmp_path, '{"keep_history": false}')
    assert load_config()["keep_history"] is False


def test_keep_history_string_is_not_coerced(monkeypatch, tmp_path):
    # bool("false") is True: a string must fall back to the safe
    # default (off), never enable plaintext history.
    import warnings

    _write_config(monkeypatch, tmp_path, '{"keep_history": "false"}')
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert load_config()["keep_history"] is False
    _write_config(monkeypatch, tmp_path, '{"keep_history": "true"}')
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert load_config()["keep_history"] is False


def test_max_history_clamped_and_typed(monkeypatch, tmp_path):
    import warnings

    _write_config(monkeypatch, tmp_path, '{"max_history": 999999}')
    assert load_config()["max_history"] == 1000
    _write_config(monkeypatch, tmp_path, '{"max_history": 0}')
    assert load_config()["max_history"] == 0
    _write_config(monkeypatch, tmp_path, '{"max_history": -5}')
    assert load_config()["max_history"] == 0
    for bad in ('"200"', "true", "2.5", "null"):
        _write_config(monkeypatch, tmp_path, '{"max_history": %s}' % bad)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            assert load_config()["max_history"] == DEFAULT_CONFIG["max_history"]


def test_invalid_hotkeys_fall_back_to_defaults(monkeypatch, tmp_path):
    import warnings

    for bad in ("123", '"a"', '"<ctrl>+c"', '"<shift>+k"', '"<ctrl>+<ctrl>+k"',
                '"<ctrl>+<shift>+<evil>"', '"^c"', '""', "null"):
        _write_config(monkeypatch, tmp_path, '{"convert_hotkey": %s}' % bad)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            config = load_config()
        assert config["convert_hotkey"] == DEFAULT_CONFIG["convert_hotkey"], bad


def test_valid_hotkeys_accepted():
    assert normalize_hotkey("<alt>+k") == "<alt>+k"
    assert normalize_hotkey("<ctrl>+<shift>+c") == "<ctrl>+<shift>+c"
    assert normalize_hotkey("<ctrl>+<alt>+<f5>") == "<ctrl>+<alt>+<f5>"
    assert normalize_hotkey(123) == ""
    assert normalize_hotkey(None) == ""
    assert normalize_hotkey("a") == ""
    assert normalize_hotkey("<ctrl>+c") == ""


def test_identical_hotkeys_are_reset(monkeypatch, tmp_path):
    import warnings

    _write_config(
        monkeypatch, tmp_path,
        '{"convert_hotkey": "<ctrl>+<shift>+j",'
        ' "undo_hotkey": "<ctrl>+<shift>+j"}',
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        config = load_config()
    assert config["convert_hotkey"] != config["undo_hotkey"]


def test_oversized_config_falls_back_and_is_backed_up(monkeypatch, tmp_path):
    from keylayoutfixer.config import MAX_CONFIG_BYTES

    config_dir = _write_config(
        monkeypatch, tmp_path, '{"pad": "' + "x" * MAX_CONFIG_BYTES + '"}'
    )
    assert load_config() == DEFAULT_CONFIG
    assert (config_dir / "config.json.corrupt").exists()


def test_save_config_private_permissions(monkeypatch, tmp_path):
    import os
    import stat

    if os.name != "posix":
        import pytest

        pytest.skip("POSIX modes only")
    config_dir = tmp_path / "config"
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(config_dir))
    save_config(dict(DEFAULT_CONFIG, keep_history=True))
    assert stat.S_IMODE(config_dir.stat().st_mode) == 0o700
    assert stat.S_IMODE((config_dir / "config.json").stat().st_mode) == 0o600
    # Explicit opt-in survives the save/load round trip.
    assert load_config()["keep_history"] is True


def test_save_config_does_not_follow_planted_tmp_symlink(monkeypatch, tmp_path):
    import os

    if os.name != "posix":
        import pytest

        pytest.skip("symlinks need POSIX here")
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    victim = tmp_path / "victim.txt"
    victim.write_text("do not overwrite", encoding="utf-8")
    (config_dir / "config.json.tmp").symlink_to(victim)
    monkeypatch.setenv("KEYLAYOUTFIXER_CONFIG_DIR", str(config_dir))
    save_config(dict(DEFAULT_CONFIG))
    assert victim.read_text(encoding="utf-8") == "do not overwrite"
    assert (config_dir / "config.json").exists()
