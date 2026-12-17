import wx

try:
    from src.localization import TRANSLATIONS
except ImportError:
    from localization import TRANSLATIONS


class MediaInfoDialog(wx.Dialog):
    def __init__(self, parent, info_text, current_lang="en"):
        title = TRANSLATIONS[current_lang]["media_info_title"]
        close_lbl = TRANSLATIONS[current_lang]["close"]
        super().__init__(parent, title=title, size=(480, 360))
        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        self.txt_info = wx.TextCtrl(
            panel,
            value=info_text,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2,
        )
        self.txt_info.SetName("Media Information Text")
        sizer.Add(self.txt_info, 1, wx.EXPAND | wx.ALL, 12)

        btn_close = wx.Button(panel, wx.ID_CLOSE, close_lbl)
        btn_close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        sizer.Add(btn_close, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 12)

        panel.SetSizer(sizer)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)
        self.txt_info.SetFocus()
        self.CenterOnParent()

    def on_char_hook(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CANCEL)
        else:
            event.Skip()


class KeyboardShortcutsDialog(wx.Dialog):
    def __init__(self, parent, current_lang="en"):
        tr = TRANSLATIONS.get(current_lang, TRANSLATIONS["en"])
        super().__init__(parent, title=tr["shortcuts_title"], size=(540, 440))
        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        self.txt_shortcuts = wx.TextCtrl(
            panel,
            value=tr["shortcuts_content"],
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2,
        )
        self.txt_shortcuts.SetName("Keyboard Shortcuts List")
        sizer.Add(self.txt_shortcuts, 1, wx.EXPAND | wx.ALL, 12)

        btn_close = wx.Button(panel, wx.ID_CLOSE, tr["close"])
        btn_close.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_CLOSE))
        sizer.Add(btn_close, 0, wx.ALIGN_RIGHT | wx.RIGHT | wx.BOTTOM, 12)

        panel.SetSizer(sizer)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_char_hook)
        self.txt_shortcuts.SetFocus()
        self.CenterOnParent()

    def on_char_hook(self, event):
        if event.GetKeyCode() == wx.WXK_ESCAPE:
            self.EndModal(wx.ID_CLOSE)
        else:
            event.Skip()


class AboutDialog(wx.Dialog):
    def __init__(self, parent, current_lang="en"):
        title_str = TRANSLATIONS[current_lang]["about_title"]
        about_text = TRANSLATIONS[current_lang]["about_content"]

        super().__init__(parent, title=title_str, size=(460, 300))
        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        self.txt_about = wx.TextCtrl(
            panel,
            value=about_text,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.TE_RICH2 | wx.NO_BORDER,
        )
        self.txt_about.SetBackgroundColour(panel.GetBackgroundColour())
        self.txt_about.SetName("About Information")
        sizer.Add(self.txt_about, 1, wx.EXPAND | wx.ALL, 15)

        btn_ok = wx.Button(panel, wx.ID_OK, "OK")
        btn_ok.Bind(wx.EVT_BUTTON, lambda e: self.EndModal(wx.ID_OK))
        sizer.Add(btn_ok, 0, wx.ALIGN_CENTER | wx.BOTTOM, 15)

        panel.SetSizer(sizer)
        self.txt_about.SetFocus()
        self.CenterOnParent()