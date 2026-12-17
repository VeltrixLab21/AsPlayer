import wx

try:
    from src.localization import TRANSLATIONS
except ImportError:
    from localization import TRANSLATIONS


class PreferencesDialog(wx.Dialog):
    def __init__(self, parent, resume_enabled, current_lang, current_theme):
        title_str = TRANSLATIONS[current_lang]["prefs_title"]
        super().__init__(parent, title=title_str, size=(440, 360))
        self.resume_enabled = resume_enabled
        self.current_lang = current_lang
        self.current_theme = current_theme

        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        self.lbl_resume_heading = wx.StaticText(panel, label=TRANSLATIONS[current_lang]["startup_behavior"])
        sizer.Add(self.lbl_resume_heading, 0, wx.ALL, 10)

        self.rb_beginning = wx.RadioButton(panel, label=TRANSLATIONS[current_lang]["play_beginning_pref"], style=wx.RB_GROUP)
        self.rb_resume = wx.RadioButton(panel, label=TRANSLATIONS[current_lang]["resume_watched"])
        self.rb_beginning.SetName("Play from beginning")
        self.rb_resume.SetName("Resume from last position")

        if self.resume_enabled:
            self.rb_resume.SetValue(True)
        else:
            self.rb_beginning.SetValue(True)

        sizer.Add(self.rb_beginning, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 5)
        sizer.Add(self.rb_resume, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.lbl_lang_heading = wx.StaticText(panel, label=TRANSLATIONS[current_lang]["app_language"])
        sizer.Add(self.lbl_lang_heading, 0, wx.ALL, 10)

        self.lang_choices = ["English", "Bahasa Indonesia"]
        self.lang_choice_ctrl = wx.Choice(panel, choices=self.lang_choices)
        self.lang_choice_ctrl.SetName("Application Language")

        if self.current_lang == "id":
            self.lang_choice_ctrl.SetSelection(1)
        else:
            self.lang_choice_ctrl.SetSelection(0)

        sizer.Add(self.lang_choice_ctrl, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        self.lbl_theme_heading = wx.StaticText(panel, label=TRANSLATIONS[current_lang]["app_theme"])
        sizer.Add(self.lbl_theme_heading, 0, wx.ALL, 10)

        self.theme_choices = [
            TRANSLATIONS[current_lang]["theme_dark"],
            TRANSLATIONS[current_lang]["theme_midnight"],
            TRANSLATIONS[current_lang]["theme_oled"],
        ]
        self.theme_choice_ctrl = wx.Choice(panel, choices=self.theme_choices)
        self.theme_choice_ctrl.SetName("Application Theme")

        theme_map = {"dark": 0, "midnight": 1, "oled": 2}
        self.theme_choice_ctrl.SetSelection(theme_map.get(self.current_theme, 0))
        sizer.Add(self.theme_choice_ctrl, 0, wx.LEFT | wx.RIGHT | wx.BOTTOM, 10)

        btn_sizer = wx.StdDialogButtonSizer()
        self.btn_ok = wx.Button(panel, wx.ID_OK, TRANSLATIONS[current_lang]["save"])
        self.btn_cancel = wx.Button(panel, wx.ID_CANCEL, TRANSLATIONS[current_lang]["cancel"])
        btn_sizer.AddButton(self.btn_ok)
        btn_sizer.AddButton(self.btn_cancel)
        btn_sizer.Realize()

        sizer.Add(btn_sizer, 0, wx.ALL | wx.ALIGN_RIGHT, 10)
        panel.SetSizer(sizer)
        self.CenterOnParent()

    def get_resume_setting(self):
        return self.rb_resume.GetValue()

    def get_language_setting(self):
        sel = self.lang_choice_ctrl.GetSelection()
        return "id" if sel == 1 else "en"

    def get_theme_setting(self):
        sel = self.theme_choice_ctrl.GetSelection()
        keys = ["dark", "midnight", "oled"]
        return keys[sel] if 0 <= sel < len(keys) else "dark"