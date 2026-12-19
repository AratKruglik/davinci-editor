"""davinci-editor settings: defaults from ../settings.json, the user's values from one file per machine.

The same file works in Claude Code, Cowork, Codex and Antigravity, so no platform's own config form is needed.
User file: $DAVINCI_EDITOR_SETTINGS, else ~/.config/davinci-editor/settings.json (only the changed keys).

python3 settings.py show            effective values as JSON (+ "_file")
python3 settings.py get <key>
python3 settings.py set <key> <value>
python3 settings.py reset <key>
python3 settings.py selftest
"""
import json
import os
import sys
import tempfile

SCHEMA_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "settings.json")


def user_file():
    return os.environ.get("DAVINCI_EDITOR_SETTINGS") or os.path.expanduser("~/.config/davinci-editor/settings.json")


def schema():
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


def read_user(path):
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise SystemExit(f"{path}: expected a JSON object")
    return data


def coerce(key, raw, spec):
    kind = spec["type"]
    if kind == "number":
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise SystemExit(f"{key}: '{raw}' is not a number")
        if value.is_integer() and isinstance(spec.get("default"), int):
            value = int(value)
        if "min" in spec and value < spec["min"] or "max" in spec and value > spec["max"]:
            raise SystemExit(f"{key}: {value} is outside {spec.get('min')}..{spec.get('max')}")
        return value
    if kind == "boolean":
        if isinstance(raw, bool):
            return raw
        text = str(raw).strip().lower()
        if text not in ("true", "false", "1", "0", "yes", "no"):
            raise SystemExit(f"{key}: '{raw}' is not true/false")
        return text in ("true", "1", "yes")
    value = str(raw)
    if kind in ("directory", "file") and value:
        value = os.path.expanduser(value)
    return value


def effective(path=None):
    path = path or user_file()
    specs, user = schema(), read_user(path)
    values = {key: spec.get("default") for key, spec in specs.items()}
    for key, raw in user.items():
        if key in specs:
            values[key] = coerce(key, raw, specs[key])
    return values


def write_user(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def set_value(key, raw, path=None):
    path = path or user_file()
    specs = schema()
    if key not in specs:
        raise SystemExit(f"unknown setting '{key}'. Known: {', '.join(specs)}")
    data = read_user(path)
    data[key] = coerce(key, raw, specs[key])
    write_user(path, data)
    return data[key]


def reset_value(key, path=None):
    path = path or user_file()
    data = read_user(path)
    data.pop(key, None)
    write_user(path, data)
    return schema()[key].get("default")


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "sub", "settings.json")
        values = effective(path)
        assert values["work_dir"] == "resolve-work" and values["pause_threshold_ms"] == 700, values
        assert set_value("pause_threshold_ms", "600", path) == 600
        assert set_value("speaker_detection", "yes", path) is True
        assert set_value("skin_strength", "0.5", path) == 0.5
        assert set_value("transcription_language", "en", path) == "en"
        values = effective(path)
        assert values["pause_threshold_ms"] == 600 and values["transcription_language"] == "en", values
        for bad in [("pause_threshold_ms", "abc"), ("pause_threshold_ms", "99999"), ("speaker_detection", "maybe"),
                    ("no_such_key", "1")]:
            try:
                set_value(*bad, path)
            except SystemExit:
                continue
            raise AssertionError(f"accepted {bad}")
        assert reset_value("pause_threshold_ms", path) == 700
        assert "pause_threshold_ms" not in read_user(path) and effective(path)["pause_threshold_ms"] == 700
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"old_removed_key": 1, "cut_handle_ms": 200}, f)
        assert effective(path)["cut_handle_ms"] == 200
    print("settings selftest ok")


def main(argv):
    if argv[:1] == ["selftest"]:
        selftest()
    elif argv[:1] == ["show"]:
        print(json.dumps({**effective(), "_file": user_file()}, ensure_ascii=False, indent=2))
    elif argv[:1] == ["get"] and len(argv) == 2:
        print(json.dumps(effective()[argv[1]], ensure_ascii=False))
    elif argv[:1] == ["set"] and len(argv) == 3:
        print(json.dumps({argv[1]: set_value(argv[1], argv[2]), "_file": user_file()}, ensure_ascii=False))
    elif argv[:1] == ["reset"] and len(argv) == 2:
        print(json.dumps({argv[1]: reset_value(argv[1]), "_file": user_file()}, ensure_ascii=False))
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv[1:])
