import wx

try:
    from src.localization import TRANSLATIONS
except ImportError:
    from localization import TRANSLATIONS


class SubtitleAppearanceDialog(wx.Dialog):
    def __init__(self, parent, sub_style, current_lang="en"):
        tr = TRANSLATIONS[current_lang]
        super().__init__(parent, title=tr["sub_app_title"], size=(400, 300))
        self.sub_style = dict(sub_style)

        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        lbl_size = wx.StaticText(panel, label=tr["sub_size_lbl"])
        sizer.Add(lbl_size, 0, wx.ALL, 8)
        self.size_choices = ["Small", "Normal", "Large", "Extra Large"]
        self.size_choice = wx.Choice(panel, choices=self.size_choices)
        self.size_choice.SetName("Font Size")

        current_size = self.sub_style.get("font_size", "Normal")
        if current_size in self.size_choices:
            self.size_choice.SetStringSelection(current_size)
        else:
            self.size_choice.SetSelection(1)
        sizer.Add(self.size_choice, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        lbl_color = wx.StaticText(panel, label=tr["sub_color_lbl"])
        sizer.Add(lbl_color, 0, wx.ALL, 8)
        self.color_choices = ["White", "Yellow", "Green", "Cyan", "Red"]
        self.color_choice = wx.Choice(panel, choices=self.color_choices)
        self.color_choice.SetName("Text Color")

        current_color = self.sub_style.get("text_color", "White")
        if current_color in self.color_choices:
            self.color_choice.SetStringSelection(current_color)
        else:
            self.color_choice.SetSelection(0)
        sizer.Add(self.color_choice, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)

        lbl_bg = wx.StaticText(panel, label=tr["sub_bg_lbl"])
        sizer.Add(lbl_bg, 0, wx.ALL, 8)
        self.bg_choices = ["Transparent", "Black Translucent", "Solid Black"]
        self.bg_choice = wx.Choice(panel, choices=self.bg_choices)
        self.bg_choice.SetName("Background Color")

        current_bg = self.sub_style.get("bg_color", "Black Translucent")
        if current_bg in self.bg_choices:
            self.bg_choice.SetStringSelection(current_bg)
        else:
            self.bg_choice.SetSelection(1)
        sizer.Add(self.bg_choice, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 15)

        btn_sizer = wx.StdDialogButtonSizer()
        btn_ok = wx.Button(panel, wx.ID_OK, tr["save"])
        btn_cancel = wx.Button(panel, wx.ID_CANCEL, tr["cancel"])
        btn_sizer.AddButton(btn_ok)
        btn_sizer.AddButton(btn_cancel)
        btn_sizer.Realize()

        sizer.Add(btn_sizer, 0, wx.ALL | wx.ALIGN_RIGHT, 10)
        panel.SetSizer(sizer)
        self.CenterOnParent()

    def get_style(self):
        return {
            "font_size": self.size_choices[self.size_choice.GetSelection()],
            "text_color": self.color_choices[self.color_choice.GetSelection()],
            "bg_color": self.bg_choices[self.bg_choice.GetSelection()],
        }