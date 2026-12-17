import pysrt


DEFAULT_SUBTITLE_ENCODINGS = ["utf-8", "cp1252", "latin-1", "utf-16"]


class SubtitleManager:
    def __init__(self, encodings=None):
        self.encodings = list(encodings) if encodings else list(DEFAULT_SUBTITLE_ENCODINGS)
        self.subtitles = None
        self.current_index = -1
        self.offset_ms = 0
        self.enabled = True
        self.position = 0
        self.per_line_offsets = {}

    def clear(self):
        self.subtitles = None
        self.current_index = -1

    def reset_sync(self):
        self.offset_ms = 0
        self.per_line_offsets.clear()

    def apply_settings(self, settings):
        if not isinstance(settings, dict):
            return
        self.offset_ms = settings.get("offset_ms", 0)
        self.enabled = settings.get("enabled", True)
        self.position = settings.get("position", 0)
        raw_per_line = settings.get("per_line_offsets", {})
        self.per_line_offsets = dict(raw_per_line) if isinstance(raw_per_line, dict) else {}

    def load_file(self, srt_path):
        for enc in self.encodings:
            try:
                self.subtitles = pysrt.open(srt_path, encoding=enc)
                self.current_index = -1
                return True
            except Exception:
                continue
        self.subtitles = None
        self.current_index = -1
        return False

    def line_count(self):
        return len(self.subtitles) if self.subtitles else 0

    def adjust_offset(self, delta_ms, apply_current_only=False):
        if apply_current_only and self.current_index != -1:
            current_line_offset = self.per_line_offsets.get(self.current_index, 0)
            new_line_offset = current_line_offset + delta_ms
            self.per_line_offsets[self.current_index] = new_line_offset
            return {
                "mode": "line",
                "line_index": self.current_index,
                "delta_ms": delta_ms,
                "offset_ms": new_line_offset,
                "offset_sec": new_line_offset / 1000.0,
            }

        self.offset_ms += delta_ms
        return {
            "mode": "global",
            "line_index": None,
            "delta_ms": delta_ms,
            "offset_ms": self.offset_ms,
            "offset_sec": self.offset_ms / 1000.0,
        }

    def get_new_speech_text(self, player_time_ms, is_playing):
        if not is_playing or not self.subtitles or not self.enabled:
            return None

        current_time_ms = player_time_ms + self.offset_ms
        found_sub = None

        for sub in self.subtitles:
            line_specific_offset = self.per_line_offsets.get(sub.index, 0)
            start_ms = sub.start.ordinal + line_specific_offset
            end_ms = sub.end.ordinal + line_specific_offset
            if start_ms <= current_time_ms <= end_ms:
                found_sub = sub
                break

        if found_sub and found_sub.index != self.current_index:
            self.current_index = found_sub.index
            return found_sub.text_without_tags.replace("\n", " ")

        if not found_sub:
            self.current_index = -1

        return None