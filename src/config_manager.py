import os
import json


DEFAULT_SUBTITLE_STYLE = {
    "font_size": "Normal",
    "text_color": "White",
    "bg_color": "Black Translucent",
}

DEFAULT_CONFIG = {
    "resume_playback": True,
    "language": "en",
    "theme": "dark",
    "playlist": [],
    "playlist_index": -1,
    "positions": {},
    "subtitles": {},
    "accessibility": {
        "tts_engine": "screen_reader",
        "tts_voice_id": "",
        "tts_rate": 200,
        "tts_volume": 100,
    },
}


class ConfigManager:
    def __init__(self, app_name="ASPlayer", config_file=None):
        if config_file:
            self.config_file = config_file
            os.makedirs(os.path.dirname(os.path.abspath(self.config_file)), exist_ok=True)
        else:
            appdata_dir = os.path.join(
                os.environ.get("APPDATA", os.path.expanduser("~")),
                app_name,
            )
            os.makedirs(appdata_dir, exist_ok=True)
            self.config_file = os.path.join(appdata_dir, "asplayer_config.json")

        self.data = self.load()

    def _default_copy(self):
        return json.loads(json.dumps(DEFAULT_CONFIG))

    def load(self):
        cfg = self._default_copy()
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    for key, default_val in cfg.items():
                        if key not in loaded or loaded[key] is None:
                            loaded[key] = default_val
                        elif isinstance(default_val, dict) and isinstance(loaded[key], dict):
                            merged_sub = dict(default_val)
                            merged_sub.update(loaded[key])
                            loaded[key] = merged_sub
                    return loaded
            except Exception:
                pass
        return cfg

    def save(self):
        try:
            temp_file = self.config_file + ".tmp"
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=4)
            os.replace(temp_file, self.config_file)
        except Exception as e:
            print(f"Gagal menyimpan konfigurasi: {e}")

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value, save_immediately=True):
        self.data[key] = value
        if save_immediately:
            self.save()

    def save_playlist_state(self, playlist, playlist_index):
        valid_idx = playlist_index if 0 <= playlist_index < len(playlist) else -1
        self.data["playlist"] = list(playlist)
        self.data["playlist_index"] = valid_idx
        self.save()

    def load_valid_playlist(self):
        saved_items = self.data.get("playlist", [])
        if not isinstance(saved_items, list) or not saved_items:
            return [], -1, False

        valid_items = [p for p in saved_items if isinstance(p, str) and os.path.exists(p)]
        saved_idx = self.data.get("playlist_index", -1)

        if not valid_items:
            new_idx = -1
        elif isinstance(saved_idx, int) and 0 <= saved_idx < len(saved_items):
            target_path = saved_items[saved_idx]
            new_idx = valid_items.index(target_path) if target_path in valid_items else 0
        else:
            new_idx = 0

        changed = (len(valid_items) != len(saved_items)) or (saved_idx != new_idx)
        return valid_items, new_idx, changed

    def get_saved_position(self, media_path):
        positions = self.data.get("positions", {})
        if isinstance(positions, dict):
            return positions.get(media_path, 0)
        return 0

    def record_position(self, media_path, current_ms, total_ms):
        if not media_path or not os.path.exists(media_path):
            return
        if "positions" not in self.data or not isinstance(self.data["positions"], dict):
            self.data["positions"] = {}

        if current_ms > 3000 and (total_ms <= 0 or (total_ms - current_ms) > 5000):
            self.data["positions"][media_path] = current_ms
        elif total_ms > 0 and (total_ms - current_ms) <= 5000:
            self.data["positions"].pop(media_path, None)
        self.save()

    def get_subtitle_settings(self, media_path):
        sub_cfg = self.data.get("subtitles", {}).get(media_path, {})
        raw_per_line = sub_cfg.get("per_line_offsets", {})
        per_line_offsets = {}
        if isinstance(raw_per_line, dict):
            for k, v in raw_per_line.items():
                try:
                    per_line_offsets[int(k)] = v
                except (ValueError, TypeError):
                    continue

        style_cfg = dict(DEFAULT_SUBTITLE_STYLE)
        if isinstance(sub_cfg.get("style"), dict):
            style_cfg.update(sub_cfg["style"])

        return {
            "offset_ms": sub_cfg.get("offset_ms", 0),
            "enabled": sub_cfg.get("enabled", True),
            "position": sub_cfg.get("position", 0),
            "per_line_offsets": per_line_offsets,
            "style": style_cfg,
        }

    def save_subtitle_settings(self, media_path, offset_ms, enabled, position, per_line_offsets, style):
        if not media_path or not os.path.exists(media_path):
            return
        if "subtitles" not in self.data or not isinstance(self.data["subtitles"], dict):
            self.data["subtitles"] = {}

        serialized_per_line = {str(k): v for k, v in per_line_offsets.items()}
        self.data["subtitles"][media_path] = {
            "offset_ms": offset_ms,
            "enabled": enabled,
            "position": position,
            "per_line_offsets": serialized_per_line,
            "style": dict(style),
        }
        self.save()

    def get_accessibility_settings(self):
        acc = dict(DEFAULT_CONFIG["accessibility"])
        saved_acc = self.data.get("accessibility", {})
        if isinstance(saved_acc, dict):
            acc.update(saved_acc)
        return acc

    def update_accessibility_settings(self, new_settings):
        acc = self.get_accessibility_settings()
        acc.update(new_settings)
        self.data["accessibility"] = acc
        self.save()