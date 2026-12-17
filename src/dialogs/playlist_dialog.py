import os
import random
import wx

try:
    from src.localization import TRANSLATIONS
except ImportError:
    from localization import TRANSLATIONS


class PlaylistDialog(wx.Dialog):
    def __init__(self, parent, playlist, current_index, current_lang="en"):
        self.current_lang = current_lang
        tr = TRANSLATIONS[current_lang]
        super().__init__(parent, title=tr["playlist_title"], size=(640, 480))
        self.parent_frame = parent
        self.playlist = list(playlist)
        self.current_index = current_index

        panel = wx.Panel(self)
        sizer = wx.BoxSizer(wx.VERTICAL)

        lbl = wx.StaticText(panel, label=tr["playlist_lbl"])
        sizer.Add(lbl, 0, wx.ALL, 10)

        self.listbox = wx.ListBox(panel, style=wx.LB_SINGLE)
        self.listbox.SetName("Playlist Items Listbox")
        self.refresh_list()
        sizer.Add(self.listbox, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)

        btn_sizer = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_add = wx.Button(panel, label=tr["playlist_add"])
        self.btn_play = wx.Button(panel, label=tr["playlist_play"])
        self.btn_remove = wx.Button(panel, label=tr["playlist_remove"])
        self.btn_more = wx.Button(panel, label=tr["playlist_more"])
        self.btn_close = wx.Button(panel, wx.ID_CANCEL, tr["close"])

        btn_sizer.Add(self.btn_add, 0, wx.RIGHT, 5)
        btn_sizer.Add(self.btn_play, 0, wx.RIGHT, 5)
        btn_sizer.Add(self.btn_remove, 0, wx.RIGHT, 5)
        btn_sizer.Add(self.btn_more, 0, wx.RIGHT, 5)
        btn_sizer.AddStretchSpacer()
        btn_sizer.Add(self.btn_close, 0)

        sizer.Add(btn_sizer, 0, wx.ALL | wx.ALIGN_CENTER, 10)
        panel.SetSizer(sizer)

        self.ID_CLEAR_ALL_ACCEL = wx.NewIdRef()
        self.Bind(wx.EVT_MENU, self.on_clear_all, id=self.ID_CLEAR_ALL_ACCEL)
        self.SetAcceleratorTable(wx.AcceleratorTable([
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, ord("c"), self.ID_CLEAR_ALL_ACCEL),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, ord("C"), self.ID_CLEAR_ALL_ACCEL),
        ]))

        self.btn_add.Bind(wx.EVT_BUTTON, self.on_add_files)
        self.btn_play.Bind(wx.EVT_BUTTON, self.on_play_selected)
        self.btn_remove.Bind(wx.EVT_BUTTON, self.on_remove_item)
        self.btn_more.Bind(wx.EVT_BUTTON, self.on_show_more_options)

        self.listbox.Bind(wx.EVT_LISTBOX_DCLICK, self.on_play_selected)
        self.listbox.Bind(wx.EVT_KEY_DOWN, self.on_list_key)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_dialog_char_hook)

        self.listbox.SetFocus()
        self.CenterOnParent()

    def _sync_playlist_to_parent(self):
        self.parent_frame.playlist = list(self.playlist)
        self.parent_frame.playlist_index = self.current_index
        self.parent_frame.save_playlist_state()

    def refresh_list(self, select_idx=None):
        self.listbox.Clear()
        for idx, item in enumerate(self.playlist):
            name = os.path.basename(item)
            prefix = "[Playing] " if idx == self.current_index else ""
            self.listbox.Append(f"{idx + 1}. {prefix}{name}")

        if select_idx is not None and 0 <= select_idx < len(self.playlist):
            self.listbox.SetSelection(select_idx)
        elif 0 <= self.current_index < len(self.playlist):
            self.listbox.SetSelection(self.current_index)
        elif len(self.playlist) > 0:
            self.listbox.SetSelection(0)

    def move_item(self, direction):
        sel = self.listbox.GetSelection()
        if sel == wx.NOT_FOUND:
            return

        new_sel = sel + direction
        if 0 <= new_sel < len(self.playlist):
            item = self.playlist.pop(sel)
            self.playlist.insert(new_sel, item)

            if self.current_index == sel:
                self.current_index = new_sel
            elif self.current_index == new_sel:
                self.current_index = sel

            self._sync_playlist_to_parent()
            self.refresh_list(select_idx=new_sel)

            file_name = os.path.basename(item)
            announcement = f"Moved {file_name} to position {new_sel + 1} of {len(self.playlist)}"
            self.parent_frame.speak(announcement)

    def on_add_files(self, event):
        wildcard = "Media Files (*.mp4;*.mkv;*.avi;*.mov;*.webm;*.ts;*.mp3;*.wav;*.flac;*.aac;*.ogg;*.m4a)|*.mp4;*.mkv;*.avi;*.mov;*.webm;*.ts;*.mp3;*.wav;*.flac;*.aac;*.ogg;*.m4a|All files (*.*)|*.*"
        dlg = wx.FileDialog(
            self,
            "Add Media to Playlist",
            wildcard=wildcard,
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE,
        )
        if dlg.ShowModal() == wx.ID_OK:
            paths = dlg.GetPaths()
            self.playlist.extend(paths)
            self._sync_playlist_to_parent()
            self.refresh_list()
            self.parent_frame.speak(f"Added {len(paths)} items to playlist")
        dlg.Destroy()

    def on_remove_item(self, event):
        sel = self.listbox.GetSelection()
        if sel != wx.NOT_FOUND:
            removed_name = os.path.basename(self.playlist[sel])
            self.playlist.pop(sel)
            if sel < self.current_index:
                self.current_index -= 1
            elif sel == self.current_index:
                self.current_index = -1
            self._sync_playlist_to_parent()
            self.refresh_list()
            self.parent_frame.speak(f"Removed {removed_name}")

    def on_clear_all(self, event=None):
        self.playlist.clear()
        self.current_index = -1
        self._sync_playlist_to_parent()
        self.refresh_list()
        self.parent_frame.speak("Playlist cleared")

    def on_shuffle_action(self, event=None):
        if len(self.playlist) > 1:
            current_item = self.playlist[self.current_index] if 0 <= self.current_index < len(self.playlist) else None
            random.shuffle(self.playlist)
            if current_item in self.playlist:
                self.current_index = self.playlist.index(current_item)
            self._sync_playlist_to_parent()
            self.refresh_list()
            self.parent_frame.speak("Playlist shuffled")

    def on_cycle_repeat_action(self, event=None):
        self.parent_frame.on_cycle_repeat_action(event)

    def on_show_more_options(self, event):
        tr = TRANSLATIONS.get(self.parent_frame.config.get("language", self.current_lang), TRANSLATIONS["en"])
        menu = wx.Menu()
        id_move_up = wx.NewIdRef()
        id_move_down = wx.NewIdRef()
        id_shuffle = wx.NewIdRef()
        id_repeat = wx.NewIdRef()
        id_clear = wx.NewIdRef()

        menu.Append(id_move_up, tr["more_move_up"])
        menu.Append(id_move_down, tr["more_move_down"])
        menu.AppendSeparator()
        menu.Append(id_shuffle, tr["more_shuffle"])
        menu.Append(id_repeat, tr["more_repeat"])
        menu.AppendSeparator()
        menu.Append(id_clear, tr["more_clear"])

        menu.Bind(wx.EVT_MENU, lambda e: self.move_item(-1), id=id_move_up)
        menu.Bind(wx.EVT_MENU, lambda e: self.move_item(1), id=id_move_down)
        menu.Bind(wx.EVT_MENU, self.on_shuffle_action, id=id_shuffle)
        menu.Bind(wx.EVT_MENU, self.on_cycle_repeat_action, id=id_repeat)
        menu.Bind(wx.EVT_MENU, self.on_clear_all, id=id_clear)

        self.PopupMenu(menu, self.btn_more.GetPosition())
        menu.Destroy()

    def on_play_selected(self, event):
        sel = self.listbox.GetSelection()
        if sel != wx.NOT_FOUND and sel < len(self.playlist):
            self.parent_frame.playlist = list(self.playlist)
            self.parent_frame.play_playlist_index(sel)
            self.EndModal(wx.ID_OK)

    def _handle_shortcut_key(self, event):
        key = event.GetKeyCode()
        alt_down = event.AltDown()
        ctrl_down = event.ControlDown()

        if alt_down and key in (ord("r"), ord("R")):
            self.on_remove_item(None)
            return True
        if not alt_down and not ctrl_down:
            if key == wx.WXK_DELETE:
                self.on_remove_item(None)
                return True
            if key in (ord("c"), ord("C")):
                self.on_clear_all()
                return True
            if key in (ord("s"), ord("S")):
                self.on_shuffle_action()
                return True
            if key in (ord("r"), ord("R")):
                self.on_cycle_repeat_action()
                return True
        return False

    def on_dialog_char_hook(self, event):
        if self._handle_shortcut_key(event):
            return
        event.Skip()

    def on_list_key(self, event):
        key = event.GetKeyCode()
        alt_down = event.AltDown()

        if key == wx.WXK_RETURN and not alt_down:
            self.on_play_selected(None)
        elif key == wx.WXK_UP and alt_down:
            self.move_item(-1)
        elif key == wx.WXK_DOWN and alt_down:
            self.move_item(1)
        elif self._handle_shortcut_key(event):
            pass
        else:
            event.Skip()