import threading
import pyttsx3
import accessible_output2.outputs.auto


class SpeechEngine:
    def __init__(self, config_manager=None):
        self.config_manager = config_manager
        try:
            self.screen_reader = accessible_output2.outputs.auto.Auto()
        except Exception:
            self.screen_reader = None

    def get_accessibility_config(self):
        if self.config_manager is not None:
            return self.config_manager.get_accessibility_settings()
        return {
            "tts_engine": "screen_reader",
            "tts_voice_id": "",
            "tts_rate": 200,
            "tts_volume": 100,
        }

    def speak(self, text, is_subtitle=False):
        if not text:
            return

        acc_cfg = self.get_accessibility_config()
        if is_subtitle and acc_cfg.get("tts_engine") == "sapi5":
            voice_id = acc_cfg.get("tts_voice_id", "")
            rate = acc_cfg.get("tts_rate", 200)
            volume = acc_cfg.get("tts_volume", 100) / 100.0

            def _sapi_speak():
                try:
                    eng = pyttsx3.init()
                    if voice_id:
                        eng.setProperty("voice", voice_id)
                    eng.setProperty("rate", rate)
                    eng.setProperty("volume", volume)
                    eng.say(text)
                    eng.runAndWait()
                    eng.stop()
                except Exception:
                    pass

            threading.Thread(target=_sapi_speak, daemon=True).start()
        else:
            if self.screen_reader:
                try:
                    self.screen_reader.output(text)
                except Exception:
                    pass