import threading
import wx
import pyttsx3

try:
    from src.localization import TRANSLATIONS
except ImportError:
    from localization import TRANSLATIONS


class AccessibilityDialog(wx.Dialog):
    def __init__(self, parent, acc_config, current_lang="en"):
        self.current_lang = current_lang
        tr = TRANSLATIONS[current_lang]
        super().__init__(parent, title=tr["acc_dialog_title"], size=(460, 380))
        self.acc_config = dict(acc_config)

        self.voices_list = []
        try:
            temp_engine = pyttsx3.init()
            voices = temp_engine.getProperty("voices")
            for v in voices:
                self.voices_list.append((v.id, v.name))
            temp_engine.stop()
        except Exception:
            pass

        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        lbl_engine = wx.StaticText(panel, label=tr["tts_engine_label"])
        sizer.Add(lbl_engine, 0, wx.ALL, 10)

        self.rb_screen_reader = wx.RadioButton(panel, label=tr["tts_screen_reader"], style=wx.RB_GROUP)
        self.rb_sapi_tts = wx.RadioButton(panel, label=tr["tts_sapi5"])
        self.rb_screen_reader.SetName("Screen Reader Engine")
        self.rb_sapi_tts.SetName("SAPI5 Engine")

        if self.acc_config.get("tts_engine", "screen_reader") == "sapi5":
            self.rb_sapi_tts.SetValue(True)
        else:
            self.rb_screen_reader.SetValue(True)

        sizer.Add(self.rb_screen_reader, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)
        sizer.Add(self.rb_sapi_tts, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.tts_panel = wx.Panel(panel)
        tts_sizer = wx.BoxSizer(wx.VERTICAL)

        lbl_voice = wx.StaticText(self.tts_panel, label=tr["tts_voice_label"])
        tts_sizer.Add(lbl_voice, 0, wx.BOTTOM, 3)

        voice_names = [v[1] for v in self.voices_list] if self.voices_list else ["Default System Voice"]
        self.choice_voice = wx.Choice(self.tts_panel, choices=voice_names)
        self.choice_voice.SetName("TTS Voice")

        saved_voice_id = self.acc_config.get("tts_voice_id", "")
        selected_idx = 0
        for idx, (vid, _) in enumerate(self.voices_list):
            if vid == saved_voice_id:
                selected_idx = idx
                break
        self.choice_voice.SetSelection(selected_idx)
        tts_sizer.Add(self.choice_voice, 0, wx.EXPAND | wx.BOTTOM, 10)

        lbl_rate = wx.StaticText(self.tts_panel, label=tr["tts_rate_label"])
        tts_sizer.Add(lbl_rate, 0, wx.BOTTOM, 3)
        self.slider_rate = wx.Slider(
            self.tts_panel,
            value=self.acc_config.get("tts_rate", 200),
            minValue=100,
            maxValue=400,
            style=wx.SL_HORIZONTAL | wx.SL_LABELS,
        )
        self.slider_rate.SetName("Speech Rate")
        tts_sizer.Add(self.slider_rate, 0, wx.EXPAND | wx.BOTTOM, 10)

        lbl_vol = wx.StaticText(self.tts_panel, label=tr["tts_vol_label"])
        tts_sizer.Add(lbl_vol, 0, wx.BOTTOM, 3)
        self.slider_vol = wx.Slider(
            self.tts_panel,
            value=self.acc_config.get("tts_volume", 100),
            minValue=0,
            maxValue=100,
            style=wx.SL_HORIZONTAL | wx.SL_LABELS,
        )
        self.slider_vol.SetName("Speech Volume")
        tts_sizer.Add(self.slider_vol, 0, wx.EXPAND | wx.BOTTOM, 5)

        self.tts_panel.SetSizer(tts_sizer)
        sizer.Add(self.tts_panel, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 15)

        btn_sizer = wx.StdDialogButtonSizer()
        self.btn_test = wx.Button(panel, label=tr["tts_test_btn"])
        btn_ok = wx.Button(panel, wx.ID_OK, tr["save"])
        btn_cancel = wx.Button(panel, wx.ID_CANCEL, tr["cancel"])

        btn_sizer.AddButton(btn_ok)
        btn_sizer.AddButton(btn_cancel)
        btn_sizer.Realize()

        bottom_row = wx.BoxSizer(wx.HORIZONTAL)
        bottom_row.Add(self.btn_test, 0, wx.ALL, 10)
        bottom_row.AddStretchSpacer()
        bottom_row.Add(btn_sizer, 0, wx.ALL, 10)

        sizer.Add(bottom_row, 0, wx.EXPAND)
        panel.SetSizer(sizer)

        self.rb_screen_reader.Bind(wx.EVT_RADIOBUTTON, self.on_engine_changed)
        self.rb_sapi_tts.Bind(wx.EVT_RADIOBUTTON, self.on_engine_changed)
        self.btn_test.Bind(wx.EVT_BUTTON, self.on_test_voice)

        self.update_controls_state()
        self.CenterOnParent()

    def on_engine_changed(self, event):
        self.update_controls_state()

    def update_controls_state(self):
        is_sapi = self.rb_sapi_tts.GetValue()
        self.tts_panel.Enable(is_sapi)
        self.btn_test.Enable(is_sapi)

    def on_test_voice(self, event):
        rate = self.slider_rate.GetValue()
        vol = self.slider_vol.GetValue() / 100.0
        sel_idx = self.choice_voice.GetSelection()
        voice_id = self.voices_list[sel_idx][0] if (self.voices_list and sel_idx != wx.NOT_FOUND) else None
        test_phrase = TRANSLATIONS[self.current_lang]["tts_test_phrase"]

        def _speak_test():
            try:
                eng = pyttsx3.init()
                if voice_id:
                    eng.setProperty("voice", voice_id)
                eng.setProperty("rate", rate)
                eng.setProperty("volume", vol)
                eng.say(test_phrase)
                eng.runAndWait()
                eng.stop()
            except Exception:
                pass

        threading.Thread(target=_speak_test, daemon=True).start()

    def get_settings(self):
        engine = "sapi5" if self.rb_sapi_tts.GetValue() else "screen_reader"
        sel_idx = self.choice_voice.GetSelection()
        voice_id = self.voices_list[sel_idx][0] if (self.voices_list and sel_idx != wx.NOT_FOUND) else ""
        return {
            "tts_engine": engine,
            "tts_voice_id": voice_id,
            "tts_rate": self.slider_rate.GetValue(),
            "tts_volume": self.slider_vol.GetValue(),
        }