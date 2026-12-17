import os
import sys
import wx
import vlc

try:
    from src.localization import TRANSLATIONS, translate
    from src.config_manager import ConfigManager
    from src.subtitle_manager import SubtitleManager
    from src.speech_engine import SpeechEngine
    from src.dialogs import (
        SubtitleAppearanceDialog,
        MediaInfoDialog,
        KeyboardShortcutsDialog,
        AboutDialog,
        AccessibilityDialog,
        PreferencesDialog,
        PlaylistDialog,
    )
except ImportError:
    from localization import TRANSLATIONS, translate
    from config_manager import ConfigManager
    from subtitle_manager import SubtitleManager
    from speech_engine import SpeechEngine
    from dialogs import (
        SubtitleAppearanceDialog,
        MediaInfoDialog,
        KeyboardShortcutsDialog,
        AboutDialog,
        AccessibilityDialog,
        PreferencesDialog,
        PlaylistDialog,
    )


VIDEO_EXTENSIONS = ('.mp4', '.mkv', '.avi', '.mov', '.webm', '.ts', '.flv', '.wmv', '.m4v')
AUDIO_EXTENSIONS = ('.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma', '.opus')
MEDIA_EXTENSIONS = VIDEO_EXTENSIONS + AUDIO_EXTENSIONS


class AsplayerWindow(wx.Frame):
    def __init__(self):
        super().__init__(None, title="ASPlayer", size=(900, 600))
        
        self.config_manager = ConfigManager(app_name="ASPlayer")
        self.config_file = self.config_manager.config_file
        self.config = self.config_manager.data

        self.speech_engine = SpeechEngine(config_manager=self.config_manager)
        self.speech = self.speech_engine.screen_reader

        self.subtitle_manager = SubtitleManager()
            
        self.vlc_instance = vlc.Instance(
            "--no-xlib",
            "--no-video-title-show",
            "--no-osd",
            "--no-lua",
            "--quiet"
        )
        self.player = self.vlc_instance.media_player_new()
        
        self.current_media_path = None
        self.playlist = []
        self.playlist_index = -1
        self.pending_seek_time = 0
        self.was_playing = False
        
        self.repeat_mode = 0
        initial_vol = self.player.audio_get_volume()
        self.last_volume = initial_vol if initial_vol is not None and initial_vol >= 0 else 100
        
        self.sub_style = {
            "font_size": "Normal",
            "text_color": "White",
            "bg_color": "Black Translucent"
        }
        
        self.init_ui()
        self.apply_theme()
        self.load_saved_playlist()
        self.init_timer()
        self.Bind(wx.EVT_CLOSE, self.on_window_close)
        self.Center()

    @property
    def srt_subtitles(self):
        return self.subtitle_manager.subtitles

    @srt_subtitles.setter
    def srt_subtitles(self, value):
        self.subtitle_manager.subtitles = value

    @property
    def current_sub_index(self):
        return self.subtitle_manager.current_index

    @current_sub_index.setter
    def current_sub_index(self, value):
        self.subtitle_manager.current_index = value

    @property
    def sub_offset_ms(self):
        return self.subtitle_manager.offset_ms

    @sub_offset_ms.setter
    def sub_offset_ms(self, value):
        self.subtitle_manager.offset_ms = value

    @property
    def sub_enabled(self):
        return self.subtitle_manager.enabled

    @sub_enabled.setter
    def sub_enabled(self, value):
        self.subtitle_manager.enabled = value

    @property
    def sub_position(self):
        return self.subtitle_manager.position

    @sub_position.setter
    def sub_position(self, value):
        self.subtitle_manager.position = value

    @property
    def per_line_offsets(self):
        return self.subtitle_manager.per_line_offsets

    @per_line_offsets.setter
    def per_line_offsets(self, value):
        self.subtitle_manager.per_line_offsets = value

    def tr(self, key):
        lang = self.config.get("language", "en")
        return translate(lang, key)

    def _capture_and_restore_volume(self, force_restore=False):
        current_vol = self.player.audio_get_volume()
        if not force_restore and current_vol is not None and current_vol >= 0:
            self.last_volume = current_vol
        elif self.last_volume is not None and self.last_volume >= 0:
            try:
                self.player.audio_set_volume(self.last_volume)
            except Exception:
                pass

    def save_config(self):
        self.config_manager.save()

    def save_playlist_state(self):
        self.config_manager.save_playlist_state(self.playlist, self.playlist_index)

    def load_saved_playlist(self):
        valid_items, new_idx, changed = self.config_manager.load_valid_playlist()
        self.playlist = valid_items
        self.playlist_index = new_idx
        if changed:
            self.save_playlist_state()

    def apply_theme(self):
        theme = self.config.get("theme", "dark")
        if theme == "midnight":
            bg_color = wx.Colour(15, 23, 42)
        elif theme == "oled":
            bg_color = wx.Colour(0, 0, 0)
        else:
            bg_color = wx.Colour(30, 30, 30)
            
        if hasattr(self, 'video_panel') and self.video_panel:
            self.video_panel.SetBackgroundColour(bg_color)
            self.video_panel.Refresh()

    def record_current_position(self):
        if self.current_media_path and os.path.exists(self.current_media_path) and self.player:
            current_ms = self.player.get_time()
            total_ms = self.player.get_length()
            self.config_manager.record_position(self.current_media_path, current_ms, total_ms)

    def save_current_subtitle_settings(self):
        if self.current_media_path and os.path.exists(self.current_media_path):
            self.config_manager.save_subtitle_settings(
                self.current_media_path,
                self.sub_offset_ms,
                self.sub_enabled,
                self.sub_position,
                self.per_line_offsets,
                self.sub_style,
            )

    def load_media_subtitle_settings(self, path):
        sub_cfg = self.config_manager.get_subtitle_settings(path)
        self.subtitle_manager.apply_settings(sub_cfg)
        self.sub_style = sub_cfg["style"]

    def rebuild_menu_bar(self):
        menubar = wx.MenuBar()

        file_menu = wx.Menu()
        open_submenu = wx.Menu()
        open_submenu.Append(self.ID_OPEN_MEDIA, self.tr("open_file"))
        open_submenu.Append(self.ID_OPEN_FOLDER, self.tr("open_folder"))

        file_menu.AppendSubMenu(open_submenu, self.tr("menu_open"))
        file_menu.Append(self.ID_OPEN_SUB, self.tr("open_sub"))
        file_menu.AppendSeparator()
        file_menu.Append(self.ID_PLAYLIST, self.tr("playlist_mgr"))
        file_menu.Append(self.ID_MEDIA_INFO, self.tr("media_info"))
        file_menu.AppendSeparator()
        file_menu.Append(self.ID_EXIT, self.tr("exit"))

        view_menu = wx.Menu()
        view_menu.Append(self.ID_FS_KEEP_AR, self.tr("fs_keep_ar"))
        view_menu.Append(self.ID_FS_STRETCH, self.tr("fs_stretch"))

        playback_menu = wx.Menu()
        playback_menu.Append(self.ID_PB_PLAYPAUSE, self.tr("play_pause"))
        playback_menu.Append(self.ID_PB_STOP, self.tr("stop"))
        playback_menu.AppendSeparator()
        playback_menu.Append(self.ID_PB_REWIND, self.tr("rew_5s"))
        playback_menu.Append(self.ID_PB_FORWARD, self.tr("fwd_5s"))
        playback_menu.Append(self.ID_PB_BEGINNING, self.tr("play_beginning"))
        playback_menu.AppendSeparator()

        playback_menu.Append(self.ID_PB_NEXT, self.tr("next_item"))
        playback_menu.Append(self.ID_PB_PREV, self.tr("prev_item"))
        playback_menu.AppendSeparator()

        jump_submenu = wx.Menu()
        jump_submenu.Append(self.ID_JUMP_REW_30S, self.tr("jump_rew_30s"))
        jump_submenu.Append(self.ID_JUMP_FWD_30S, self.tr("jump_fwd_30s"))
        jump_submenu.Append(self.ID_JUMP_REW_1M, self.tr("jump_rew_1m"))
        jump_submenu.Append(self.ID_JUMP_FWD_1M, self.tr("jump_fwd_1m"))
        jump_submenu.Append(self.ID_JUMP_REW_5M, self.tr("jump_rew_5m"))
        jump_submenu.Append(self.ID_JUMP_FWD_5M, self.tr("jump_fwd_5m"))

        playback_menu.AppendSubMenu(jump_submenu, self.tr("jump_to"))

        volume_submenu = wx.Menu()
        volume_submenu.Append(self.ID_VOL_UP, self.tr("vol_up"))
        volume_submenu.Append(self.ID_VOL_DOWN, self.tr("vol_down"))
        volume_submenu.Append(self.ID_VOL_MUTE, self.tr("vol_mute"))

        playback_menu.AppendSubMenu(volume_submenu, self.tr("volume"))
        playback_menu.AppendSeparator()

        self.menu_resume_item = playback_menu.AppendCheckItem(
            self.ID_PB_TOGGLE_RESUME,
            self.tr("resume_pos_toggle")
        )
        self.menu_resume_item.Check(self.config.get("resume_playback", True))

        tools_menu = wx.Menu()

        sub_settings_menu = wx.Menu()
        sub_sync_menu = wx.Menu()

        sub_sync_menu.Append(self.ID_SUB_INC_05, self.tr("sub_inc_05"))
        sub_sync_menu.Append(self.ID_SUB_DEC_05, self.tr("sub_dec_05"))
        sub_sync_menu.Append(self.ID_SUB_INC_5, self.tr("sub_inc_5"))
        sub_sync_menu.Append(self.ID_SUB_DEC_5, self.tr("sub_dec_5"))
        sub_sync_menu.Append(self.ID_SUB_INC_50, self.tr("sub_inc_50"))
        sub_sync_menu.Append(self.ID_SUB_DEC_50, self.tr("sub_dec_50"))
        sub_sync_menu.AppendSeparator()

        self.menu_apply_current_item = sub_sync_menu.AppendCheckItem(
            self.ID_SUB_APPLY_CURRENT_ONLY,
            self.tr("sub_apply_current")
        )
        sub_sync_menu.AppendSeparator()
        sub_sync_menu.Append(self.ID_SUB_RESET_SYNC, self.tr("sub_reset"))

        self.menu_sub_toggle_item = sub_settings_menu.AppendCheckItem(self.ID_SUB_TOGGLE, self.tr("sub_toggle"))
        self.menu_sub_toggle_item.Check(self.sub_enabled)

        sub_settings_menu.Append(self.ID_SUB_APPEARANCE, self.tr("sub_appearance"))
        sub_settings_menu.AppendSeparator()
        sub_settings_menu.AppendSubMenu(sub_sync_menu, self.tr("sub_sync_menu"))
        sub_settings_menu.AppendSeparator()
        sub_settings_menu.Append(self.ID_SUB_POS_BOTTOM, self.tr("sub_pos_bottom"))
        sub_settings_menu.Append(self.ID_SUB_POS_TOP, self.tr("sub_pos_top"))

        tools_menu.AppendSubMenu(sub_settings_menu, self.tr("sub_menu"))
        tools_menu.AppendSeparator()

        accessibility_menu = wx.Menu()
        accessibility_menu.Append(self.ID_ACC_TTS_SETTINGS, self.tr("tts_settings"))

        tools_menu.AppendSubMenu(accessibility_menu, self.tr("acc_menu"))
        tools_menu.AppendSeparator()

        tools_menu.Append(self.ID_PREFERENCES, self.tr("preferences"))

        help_menu = wx.Menu()
        help_menu.Append(self.ID_SHORTCUTS, self.tr("shortcuts_menu"))
        help_menu.AppendSeparator()
        help_menu.Append(self.ID_ABOUT, self.tr("about_menu"))

        menubar.Append(file_menu, self.tr("menu_file"))
        menubar.Append(view_menu, self.tr("menu_view"))
        menubar.Append(playback_menu, self.tr("menu_playback"))
        menubar.Append(tools_menu, self.tr("menu_tools"))
        menubar.Append(help_menu, self.tr("menu_help"))

        old_menubar = self.GetMenuBar()
        self.SetMenuBar(menubar)
        if old_menubar:
            old_menubar.Destroy()

    def init_ui(self):
        panel = wx.Panel(self)
        
        self.video_panel = wx.Panel(panel)
        self.video_panel.SetBackgroundColour(wx.BLACK)
        self.video_panel.SetName("Media Viewport")
        self.video_panel.SetCanFocus(False)
        self.video_panel.Bind(wx.EVT_SET_FOCUS, lambda e: self.SetFocus())
        self.video_panel.Bind(wx.EVT_KEY_DOWN, self.on_prevent_vlc_key_leak)
        panel.Bind(wx.EVT_KEY_DOWN, self.on_prevent_vlc_key_leak)
        panel.SetFocus()
        
        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(self.video_panel, 1, wx.EXPAND)
        panel.SetSizer(sizer)
        
        self.ID_OPEN_MEDIA = wx.NewIdRef()
        self.ID_OPEN_FOLDER = wx.NewIdRef()
        self.ID_OPEN_SUB = wx.NewIdRef()
        self.ID_PLAYLIST = wx.NewIdRef()
        self.ID_MEDIA_INFO = wx.NewIdRef()
        self.ID_EXIT = wx.NewIdRef()

        self.ID_FS_KEEP_AR = wx.NewIdRef()
        self.ID_FS_STRETCH = wx.NewIdRef()

        self.ID_PB_PLAYPAUSE = wx.NewIdRef()
        self.ID_PB_STOP = wx.NewIdRef()
        self.ID_PB_REWIND = wx.NewIdRef()
        self.ID_PB_FORWARD = wx.NewIdRef()
        self.ID_PB_BEGINNING = wx.NewIdRef()
        self.ID_PB_NEXT = wx.NewIdRef()
        self.ID_PB_PREV = wx.NewIdRef()
        self.ID_PB_TOGGLE_RESUME = wx.NewIdRef()
        self.ID_PB_REPEAT_CYCLE = wx.NewIdRef()

        self.ID_JUMP_REW_30S = wx.NewIdRef()
        self.ID_JUMP_FWD_30S = wx.NewIdRef()
        self.ID_JUMP_REW_1M = wx.NewIdRef()
        self.ID_JUMP_FWD_1M = wx.NewIdRef()
        self.ID_JUMP_REW_5M = wx.NewIdRef()
        self.ID_JUMP_FWD_5M = wx.NewIdRef()

        self.ID_VOL_UP = wx.NewIdRef()
        self.ID_VOL_DOWN = wx.NewIdRef()
        self.ID_VOL_MUTE = wx.NewIdRef()

        self.ID_SUB_TOGGLE = wx.NewIdRef()
        self.ID_SUB_APPEARANCE = wx.NewIdRef()
        self.ID_SUB_POS_BOTTOM = wx.NewIdRef()
        self.ID_SUB_POS_TOP = wx.NewIdRef()

        self.ID_SUB_INC_05 = wx.NewIdRef()
        self.ID_SUB_DEC_05 = wx.NewIdRef()
        self.ID_SUB_INC_5 = wx.NewIdRef()
        self.ID_SUB_DEC_5 = wx.NewIdRef()
        self.ID_SUB_INC_50 = wx.NewIdRef()
        self.ID_SUB_DEC_50 = wx.NewIdRef()
        self.ID_SUB_RESET_SYNC = wx.NewIdRef()
        self.ID_SUB_APPLY_CURRENT_ONLY = wx.NewIdRef()

        self.ID_ACC_TTS_SETTINGS = wx.NewIdRef()
        self.ID_PREFERENCES = wx.NewIdRef()
        self.ID_SHORTCUTS = wx.NewIdRef()
        self.ID_ABOUT = wx.NewIdRef()

        self.rebuild_menu_bar()
        
        self.Bind(wx.EVT_MENU, self.on_open_media_dialog, id=self.ID_OPEN_MEDIA)
        self.Bind(wx.EVT_MENU, self.on_open_folder_dialog, id=self.ID_OPEN_FOLDER)
        self.Bind(wx.EVT_MENU, self.on_open_sub_dialog, id=self.ID_OPEN_SUB)
        self.Bind(wx.EVT_MENU, self.on_open_playlist_dialog, id=self.ID_PLAYLIST)
        self.Bind(wx.EVT_MENU, self.on_announce_status, id=self.ID_MEDIA_INFO)
        self.Bind(wx.EVT_MENU, self.on_exit, id=self.ID_EXIT)
        
        self.Bind(wx.EVT_MENU, self.on_fullscreen_keep_ar, id=self.ID_FS_KEEP_AR)
        self.Bind(wx.EVT_MENU, self.on_fullscreen_stretch, id=self.ID_FS_STRETCH)
        
        self.Bind(wx.EVT_MENU, self.on_toggle_play, id=self.ID_PB_PLAYPAUSE)
        self.Bind(wx.EVT_MENU, self.on_stop, id=self.ID_PB_STOP)
        self.Bind(wx.EVT_MENU, self.on_play_from_beginning, id=self.ID_PB_BEGINNING)
        self.Bind(wx.EVT_MENU, self.on_rewind, id=self.ID_PB_REWIND)
        self.Bind(wx.EVT_MENU, self.on_forward, id=self.ID_PB_FORWARD)
        self.Bind(wx.EVT_MENU, self.on_cycle_repeat_action, id=self.ID_PB_REPEAT_CYCLE)
        
        self.Bind(wx.EVT_MENU, lambda e: self.jump_time(-30000, "Jumped backward 30 seconds"), id=self.ID_JUMP_REW_30S)
        self.Bind(wx.EVT_MENU, lambda e: self.jump_time(30000, "Jumped forward 30 seconds"), id=self.ID_JUMP_FWD_30S)
        self.Bind(wx.EVT_MENU, lambda e: self.jump_time(-60000, "Jumped backward 1 minute"), id=self.ID_JUMP_REW_1M)
        self.Bind(wx.EVT_MENU, lambda e: self.jump_time(60000, "Jumped forward 1 minute"), id=self.ID_JUMP_FWD_1M)
        self.Bind(wx.EVT_MENU, lambda e: self.jump_time(-300000, "Jumped backward 5 minutes"), id=self.ID_JUMP_REW_5M)
        self.Bind(wx.EVT_MENU, lambda e: self.jump_time(300000, "Jumped forward 5 minutes"), id=self.ID_JUMP_FWD_5M)
        
        self.Bind(wx.EVT_MENU, self.on_volume_up, id=self.ID_VOL_UP)
        self.Bind(wx.EVT_MENU, self.on_volume_down, id=self.ID_VOL_DOWN)
        self.Bind(wx.EVT_MENU, self.on_toggle_mute, id=self.ID_VOL_MUTE)
        
        self.Bind(wx.EVT_MENU, self.on_toggle_subtitle_visibility, id=self.ID_SUB_TOGGLE)
        self.Bind(wx.EVT_MENU, self.on_open_subtitle_appearance, id=self.ID_SUB_APPEARANCE)
        
        self.Bind(wx.EVT_MENU, lambda e: self.adjust_subtitle_sync(500), id=self.ID_SUB_INC_05)
        self.Bind(wx.EVT_MENU, lambda e: self.adjust_subtitle_sync(-500), id=self.ID_SUB_DEC_05)
        self.Bind(wx.EVT_MENU, lambda e: self.adjust_subtitle_sync(5000), id=self.ID_SUB_INC_5)
        self.Bind(wx.EVT_MENU, lambda e: self.adjust_subtitle_sync(-5000), id=self.ID_SUB_DEC_5)
        self.Bind(wx.EVT_MENU, lambda e: self.adjust_subtitle_sync(50000), id=self.ID_SUB_INC_50)
        self.Bind(wx.EVT_MENU, lambda e: self.adjust_subtitle_sync(-50000), id=self.ID_SUB_DEC_50)
        
        self.Bind(wx.EVT_MENU, self.on_reset_subtitle_sync, id=self.ID_SUB_RESET_SYNC)
        self.Bind(wx.EVT_MENU, lambda e: self.set_subtitle_position(0), id=self.ID_SUB_POS_BOTTOM)
        self.Bind(wx.EVT_MENU, lambda e: self.set_subtitle_position(1), id=self.ID_SUB_POS_TOP)
        
        self.Bind(wx.EVT_MENU, self.on_open_accessibility_dialog, id=self.ID_ACC_TTS_SETTINGS)
        
        self.Bind(wx.EVT_MENU, self.on_next_item, id=self.ID_PB_NEXT)
        self.Bind(wx.EVT_MENU, self.on_prev_item, id=self.ID_PB_PREV)
        self.Bind(wx.EVT_MENU, self.on_toggle_resume_mode, id=self.ID_PB_TOGGLE_RESUME)
        self.Bind(wx.EVT_MENU, self.on_preferences, id=self.ID_PREFERENCES)
        self.Bind(wx.EVT_MENU, self.on_shortcuts, id=self.ID_SHORTCUTS)
        self.Bind(wx.EVT_MENU, self.on_about, id=self.ID_ABOUT)
        
        self.Bind(wx.EVT_CONTEXT_MENU, self.on_show_context_menu)
        self.video_panel.Bind(wx.EVT_CONTEXT_MENU, self.on_show_context_menu)

        accel_entries = [
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, ord(' '), self.ID_PB_PLAYPAUSE),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, ord('w'), self.ID_PB_BEGINNING),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, ord('r'), self.ID_PB_REPEAT_CYCLE),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_RIGHT, self.ID_PB_FORWARD),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_LEFT, self.ID_PB_REWIND),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_LEFT, self.ID_JUMP_REW_30S),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_RIGHT, self.ID_JUMP_FWD_30S),
            wx.AcceleratorEntry(wx.ACCEL_SHIFT, wx.WXK_LEFT, self.ID_JUMP_REW_1M),
            wx.AcceleratorEntry(wx.ACCEL_SHIFT, wx.WXK_RIGHT, self.ID_JUMP_FWD_1M),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_PAGEUP, self.ID_JUMP_REW_5M),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_PAGEDOWN, self.ID_JUMP_FWD_5M),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_UP, self.ID_VOL_UP),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_DOWN, self.ID_VOL_DOWN),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, ord('m'), self.ID_VOL_MUTE),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('i'), self.ID_MEDIA_INFO),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_PAGEDOWN, self.ID_PB_NEXT),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_PAGEUP, self.ID_PB_PREV),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('o'), self.ID_OPEN_MEDIA),
            wx.AcceleratorEntry(wx.ACCEL_CTRL | wx.ACCEL_SHIFT, ord('o'), self.ID_OPEN_FOLDER),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, ord('l'), self.ID_PLAYLIST),
            wx.AcceleratorEntry(wx.ACCEL_ALT, ord('o'), self.ID_OPEN_SUB),
            wx.AcceleratorEntry(wx.ACCEL_NORMAL, wx.WXK_F11, self.ID_FS_KEEP_AR),
            wx.AcceleratorEntry(wx.ACCEL_CTRL, wx.WXK_RETURN, self.ID_FS_STRETCH),
        ]
        self.SetAcceleratorTable(wx.AcceleratorTable(accel_entries))

    def on_cycle_repeat_action(self, event=None):
        self.repeat_mode = (self.repeat_mode + 1) % 3
        mode_names = ["Repeat Off", "Repeat All", "Repeat One"]
        current_name = mode_names[self.repeat_mode]
        self.speak(f"Repeat mode: {current_name}")

    def on_prevent_vlc_key_leak(self, event):
        if self.FindFocus() == self.video_panel:
            self.SetFocus()
        if event.ControlDown() and event.GetKeyCode() in (wx.WXK_UP, wx.WXK_DOWN):
            return
        event.Skip()

    def init_timer(self):
        self.timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self.on_timer_tick, self.timer)
        self.timer.Start(200)

    def speak(self, text, is_subtitle=False):
        self.speech_engine.speak(text, is_subtitle=is_subtitle)

    def on_open_media_dialog(self, event):
        wildcard = "Media Files (*.mp4;*.mkv;*.avi;*.mov;*.webm;*.ts;*.mp3;*.wav;*.flac;*.aac;*.ogg;*.m4a)|*.mp4;*.mkv;*.avi;*.mov;*.webm;*.ts;*.mp3;*.wav;*.flac;*.aac;*.ogg;*.m4a|All files (*.*)|*.*"
        dlg = wx.FileDialog(self, "Open Media File(s)", wildcard=wildcard, style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE)
        if dlg.ShowModal() == wx.ID_OK:
            paths = dlg.GetPaths()
            self.playlist = list(paths)
            self.play_playlist_index(0)
        dlg.Destroy()

    def on_open_folder_dialog(self, event):
        dlg = wx.DirDialog(self, "Select Folder Containing Media", style=wx.DD_DEFAULT_STYLE | wx.DD_DIR_MUST_EXIST)
        if dlg.ShowModal() == wx.ID_OK:
            folder_path = dlg.GetPath()
            found_media = []
            try:
                for entry in sorted(os.listdir(folder_path)):
                    full_path = os.path.join(folder_path, entry)
                    if os.path.isfile(full_path) and entry.lower().endswith(MEDIA_EXTENSIONS):
                        found_media.append(full_path)
            except Exception as e:
                self.speak(f"Error reading folder: {e}")
                dlg.Destroy()
                return

            if found_media:
                self.playlist = found_media
                self.speak(f"Found {len(found_media)} media files in folder")
                self.play_playlist_index(0)
            else:
                self.speak("No supported media files found in the selected folder")
        dlg.Destroy()

    def on_open_playlist_dialog(self, event):
        current_lang = self.config.get("language", "en")
        dlg = PlaylistDialog(self, self.playlist, self.playlist_index, current_lang=current_lang)
        dlg.ShowModal()
        dlg.Destroy()

    def format_duration(self, ms):
        if ms <= 0:
            return "Unknown"
        total_sec = ms // 1000
        hours, remainder = divmod(total_sec, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        return f"{minutes:02d}:{seconds:02d}"

    def play_playlist_index(self, index):
        if 0 <= index < len(self.playlist):
            self.playlist_index = index
            self.save_playlist_state()
            path = self.playlist[index]
            self.load_media(path)

    def load_media(self, path):
        try:
            self._capture_and_restore_volume()
            self.record_current_position()
            
            if not os.path.exists(path):
                self.speak("Berkas media tidak ditemukan.")
                return

            self.current_media_path = path
            self.was_playing = False
            
            self.load_media_subtitle_settings(path)
            self.menu_sub_toggle_item.Check(self.sub_enabled)
            
            self.player.set_hwnd(self.video_panel.GetHandle())
            
            media = self.vlc_instance.media_new(path)
            self.player.set_media(media)
            self.player.play()
            self._capture_and_restore_volume(force_restore=True)
            
            wx.CallAfter(self.SetFocus)
            
            display_name = os.path.basename(path)
            self.SetTitle(f"{display_name} - ASPlayer")
            
            playlist_info = ""
            if len(self.playlist) > 1:
                playlist_info = f"Item {self.playlist_index + 1} of {len(self.playlist)}: "
                
            saved_pos = self.config_manager.get_saved_position(path)
            if self.config.get("resume_playback", True) and saved_pos > 0:
                self.pending_seek_time = saved_pos
                sec = saved_pos // 1000
                mins, secs = divmod(sec, 60)
                self.speak(f"{playlist_info}Resuming {display_name} from {mins} minutes {secs} seconds")
            else:
                self.pending_seek_time = 0
                self.speak(f"{playlist_info}Playing {display_name}")
                
            if not path.lower().endswith(AUDIO_EXTENSIONS):
                self.check_and_load_matching_srt(path)
            else:
                self.subtitle_manager.clear()
        except Exception as e:
            self.speak("Terjadi kesalahan saat memuat berkas media.")
            print(f"Error load_media: {e}")

    def check_and_load_matching_srt(self, media_path):
        folder_dir, file_name = os.path.split(media_path)
        base_name, _ = os.path.splitext(file_name)
        srt_path = os.path.join(folder_dir, base_name + ".srt")
        
        if os.path.exists(srt_path):
            self.load_subtitle_file(srt_path)
        else:
            self.subtitle_manager.clear()
            try:
                self.player.video_set_subtitle_file("")
            except Exception:
                pass

    def load_subtitle_file(self, srt_path):
        loaded = self.subtitle_manager.load_file(srt_path)
        if loaded:
            self.speak("Subtitle loaded successfully")
            try:
                self.player.video_set_subtitle_file(srt_path)
            except Exception:
                pass
        else:
            self.speak("Failed to load subtitle file due to encoding error")

    def on_open_sub_dialog(self, event):
        wildcard = "Subtitle Files (*.srt)|*.srt|All files (*.*)|*.*"
        dlg = wx.FileDialog(self, "Open Subtitle File", wildcard=wildcard, style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST)
        if dlg.ShowModal() == wx.ID_OK:
            path = dlg.GetPath()
            self.load_subtitle_file(path)
        dlg.Destroy()

    def on_toggle_subtitle_visibility(self, event):
        self.sub_enabled = self.menu_sub_toggle_item.IsChecked()
        self.save_current_subtitle_settings()
        try:
            track_idx = 1 if self.sub_enabled else 0
            self.player.video_set_subtitle_track(track_idx)
        except Exception:
            pass
            
        if self.sub_enabled:
            self.speak("Subtitles shown")
        else:
            self.speak("Subtitles hidden")

    def on_open_subtitle_appearance(self, event):
        current_lang = self.config.get("language", "en")
        dlg = SubtitleAppearanceDialog(self, self.sub_style, current_lang=current_lang)
        if dlg.ShowModal() == wx.ID_OK:
            self.sub_style = dlg.get_style()
            self.save_current_subtitle_settings()
            self.speak("Subtitle appearance settings saved")
        dlg.Destroy()

    def adjust_subtitle_sync(self, delta_ms):
        apply_current_only = self.menu_apply_current_item.IsChecked()
        result = self.subtitle_manager.adjust_offset(delta_ms, apply_current_only=apply_current_only)
        self.save_current_subtitle_settings()

        if result["mode"] == "line":
            self.speak(
                f"Line {result['line_index']} offset adjusted by {result['delta_ms']} milliseconds. "
                f"Current line offset: {result['offset_sec']} seconds"
            )
        else:
            self.speak(
                f"Subtitle global offset adjusted by {result['delta_ms']} milliseconds. "
                f"Current offset: {result['offset_sec']} seconds"
            )

    def on_reset_subtitle_sync(self, event):
        self.subtitle_manager.reset_sync()
        self.save_current_subtitle_settings()
        self.speak("Subtitle sync reset to default for this media")

    def set_subtitle_position(self, pos):
        self.sub_position = pos
        self.save_current_subtitle_settings()
        pos_name = "Top" if pos == 1 else "Bottom"
        self.speak(f"Subtitle position set to {pos_name}")

    def on_announce_status(self, event):
        current_lang = self.config.get("language", "en")
        if not self.current_media_path:
            msg = self.tr("no_media")
            self.speak(msg)
            dlg = MediaInfoDialog(self, msg, current_lang=current_lang)
            dlg.ShowModal()
            dlg.Destroy()
            return

        current_ms = self.player.get_time()
        total_ms = self.player.get_length()
        cur_str = self.format_duration(current_ms)
        tot_str = self.format_duration(total_ms)
        state_str = self.tr("playing") if self.player.is_playing() else self.tr("paused")
        vol = self.player.audio_get_volume()
        if vol is None or vol < 0:
            vol = self.last_volume
        file_name = os.path.basename(self.current_media_path)
        
        width, height = 0, 0
        try:
            width, height = self.player.video_get_size(0)
        except Exception:
            pass
        res_str = f"{width}x{height} pixels" if width > 0 and height > 0 else "Audio Only / Unknown"
        
        bitrate_kbps = 0
        try:
            media_obj = self.player.get_media()
            if media_obj:
                stats = media_obj.get_stats()
                if stats and hasattr(stats, 'input_bitrate') and stats.input_bitrate > 0:
                    bitrate_kbps = int(stats.input_bitrate * 8 * 1024)
        except Exception:
            pass
            
        if bitrate_kbps <= 0:
            try:
                if os.path.exists(self.current_media_path) and total_ms > 0:
                    file_size_bytes = os.path.getsize(self.current_media_path)
                    duration_sec = total_ms / 1000.0
                    bitrate_kbps = int((file_size_bytes * 8) / (duration_sec * 1000))
            except Exception:
                pass

        bitrate_str = f"{bitrate_kbps} kbps" if bitrate_kbps > 0 else "Variable / Unknown"
        sub_count = self.subtitle_manager.line_count()
        sub_status = f"Loaded ({sub_count} lines)" if sub_count > 0 else "None"

        summary_speech = f"{state_str}, {file_name}, Position {cur_str} of {tot_str}, Volume {vol} percent"
        self.speak(summary_speech)

        detail_text = (
            f"File Name  : {file_name}\n"
            f"Full Path  : {self.current_media_path}\n"
            f"Status     : {state_str}\n"
            f"Position   : {cur_str} / {tot_str}\n"
            f"Length     : {tot_str}\n"
            f"Video Size : {res_str}\n"
            f"Bitrate    : {bitrate_str}\n"
            f"Volume     : {vol}%\n"
            f"Subtitle   : {sub_status}\n"
            f"Playlist   : Item {self.playlist_index + 1} of {len(self.playlist)}"
        )
        dlg = MediaInfoDialog(self, detail_text, current_lang=current_lang)
        dlg.ShowModal()
        dlg.Destroy()

    def on_open_accessibility_dialog(self, event):
        acc_cfg = self.config_manager.get_accessibility_settings()
        current_lang = self.config.get("language", "en")
        dlg = AccessibilityDialog(self, acc_cfg, current_lang=current_lang)
        if dlg.ShowModal() == wx.ID_OK:
            new_settings = dlg.get_settings()
            self.config_manager.update_accessibility_settings(new_settings)
            self.config = self.config_manager.data
            self.speak("Accessibility and speech settings saved")
        dlg.Destroy()

    def on_toggle_resume_mode(self, event):
        is_checked = self.menu_resume_item.IsChecked()
        self.config_manager.set("resume_playback", is_checked)
        if is_checked:
            self.speak("Resume from last position enabled")
        else:
            self.speak("Always play from beginning enabled")

    def on_preferences(self, event):
        dlg = PreferencesDialog(
            self, 
            self.config.get("resume_playback", True), 
            self.config.get("language", "en"),
            self.config.get("theme", "dark")
        )
        if dlg.ShowModal() == wx.ID_OK:
            new_resume = dlg.get_resume_setting()
            new_lang = dlg.get_language_setting()
            new_theme = dlg.get_theme_setting()
            
            self.config["resume_playback"] = new_resume
            self.config["language"] = new_lang
            self.config["theme"] = new_theme
            self.save_config()
            self.rebuild_menu_bar()
            self.menu_resume_item.Check(new_resume)
            self.apply_theme()
            self.speak(self.tr("prefs_saved"))
        dlg.Destroy()

    def on_shortcuts(self, event):
        current_lang = self.config.get("language", "en")
        dlg = KeyboardShortcutsDialog(self, current_lang=current_lang)
        dlg.ShowModal()
        dlg.Destroy()

    def on_about(self, event):
        current_lang = self.config.get("language", "en")
        dlg = AboutDialog(self, current_lang=current_lang)
        dlg.ShowModal()
        dlg.Destroy()

    def on_exit(self, event):
        self.Close()

    def on_window_close(self, event):
        self.record_current_position()
        self.save_playlist_state()
        self.timer.Stop()
        self.player.stop()
        event.Skip()

    def on_fullscreen_keep_ar(self, event):
        is_fs = self.IsFullScreen()
        self.ShowFullScreen(not is_fs)
        if not is_fs:
            self.player.video_set_aspect_ratio(None)
            self.player.video_set_scale(0)
            self.speak("Fullscreen keep aspect ratio enabled")
        else:
            self.speak("Windowed mode restored")

    def on_fullscreen_stretch(self, event):
        is_fs = self.IsFullScreen()
        self.ShowFullScreen(not is_fs)
        if not is_fs:
            self.player.video_set_scale(0)
            self.player.video_set_aspect_ratio("fit")
            self.speak("Fullscreen stretched enabled")
        else:
            self.player.video_set_aspect_ratio(None)
            self.speak("Windowed mode restored")

    def on_show_context_menu(self, event):
        menu = wx.Menu()
        open_sub = wx.Menu()
        item_open_media = open_sub.Append(wx.ID_ANY, self.tr("open_file"))
        item_open_folder = open_sub.Append(wx.ID_ANY, self.tr("open_folder"))
        menu.AppendSubMenu(open_sub, self.tr("menu_open"))
        
        item_open_sub = menu.Append(wx.ID_ANY, self.tr("open_sub"))
        item_playlist = menu.Append(wx.ID_ANY, self.tr("playlist_mgr"))
        item_media_info = menu.Append(wx.ID_ANY, self.tr("media_info"))
        menu.AppendSeparator()
        item_play = menu.Append(wx.ID_ANY, self.tr("play_pause"))
        item_next = menu.Append(wx.ID_ANY, self.tr("next_item"))
        item_prev = menu.Append(wx.ID_ANY, self.tr("prev_item"))
        menu.AppendSeparator()
        item_fs = menu.Append(wx.ID_ANY, self.tr("fs_keep_ar"))
        
        self.Bind(wx.EVT_MENU, self.on_open_media_dialog, item_open_media)
        self.Bind(wx.EVT_MENU, self.on_open_folder_dialog, item_open_folder)
        self.Bind(wx.EVT_MENU, self.on_open_sub_dialog, item_open_sub)
        self.Bind(wx.EVT_MENU, self.on_open_playlist_dialog, item_playlist)
        self.Bind(wx.EVT_MENU, self.on_announce_status, item_media_info)
        self.Bind(wx.EVT_MENU, self.on_toggle_play, item_play)
        self.Bind(wx.EVT_MENU, self.on_next_item, item_next)
        self.Bind(wx.EVT_MENU, self.on_prev_item, item_prev)
        self.Bind(wx.EVT_MENU, self.on_fullscreen_keep_ar, item_fs)
        
        self.PopupMenu(menu)
        menu.Destroy()

    def on_timer_tick(self, event):
        state = self.player.get_state()
        
        if state == vlc.State.Playing:
            self.was_playing = True
            self._capture_and_restore_volume()
            if self.pending_seek_time > 0:
                self.player.set_time(self.pending_seek_time)
                self.pending_seek_time = 0
        elif state == vlc.State.Ended and self.was_playing:
            self.was_playing = False
            self._capture_and_restore_volume()
            if self.repeat_mode == 2:
                self.play_playlist_index(self.playlist_index)
            elif self.playlist_index + 1 < len(self.playlist):
                self.play_playlist_index(self.playlist_index + 1)
            elif self.repeat_mode == 1:
                if len(self.playlist) > 0:
                    self.play_playlist_index(0)
            else:
                self.record_current_position()
                self.player.stop()
                self._capture_and_restore_volume(force_restore=True)
                if len(self.playlist) <= 1:
                    self.speak(self.tr("stopped"))
                else:
                    self.speak("End of playlist")
            return

        speech_text = self.subtitle_manager.get_new_speech_text(
            self.player.get_time(),
            self.player.is_playing(),
        )
        if speech_text:
            self.speak(speech_text, is_subtitle=True)

    def on_toggle_play(self, event):
        if self.player.is_playing():
            self._capture_and_restore_volume()
            self.player.pause()
            self.speak(self.tr("paused"))
        else:
            self.player.play()
            self._capture_and_restore_volume(force_restore=True)
            self.speak(self.tr("playing"))

    def on_stop(self, event):
        self._capture_and_restore_volume()
        self.record_current_position()
        self.was_playing = False
        self.player.stop()
        self._capture_and_restore_volume(force_restore=True)
        self.speak(self.tr("stopped"))

    def on_play_from_beginning(self, event):
        if not self.current_media_path:
            return
        self._capture_and_restore_volume()
        self.was_playing = False
        self.player.stop()
        self.player.play()
        self._capture_and_restore_volume(force_restore=True)
        wx.CallAfter(self._seek_to_beginning)
        self.speak(self.tr("play_beginning").split("\t")[0])

    def _seek_to_beginning(self):
        try:
            self.player.set_time(0)
            self._capture_and_restore_volume(force_restore=True)
        except Exception:
            pass

    def on_forward(self, event):
        new_time = self.player.get_time() + 5000
        self.player.set_time(new_time)
        self.speak("Forward 5 seconds")

    def on_rewind(self, event):
        new_time = max(0, self.player.get_time() - 5000)
        self.player.set_time(new_time)
        self.speak("Rewind 5 seconds")

    def jump_time(self, offset_ms, action_label):
        current_time = self.player.get_time()
        max_time = self.player.get_length()
        new_time = max(0, current_time + offset_ms)
        if max_time > 0 and new_time > max_time:
            new_time = max_time
        self.player.set_time(new_time)
        
        sec = new_time // 1000
        mins, secs = divmod(sec, 60)
        self.speak(f"{action_label}. Position {mins} minutes {secs} seconds")

    def on_next_item(self, event):
        if self.playlist_index + 1 < len(self.playlist):
            self.play_playlist_index(self.playlist_index + 1)
        elif self.repeat_mode == 1 and len(self.playlist) > 0:
            self.play_playlist_index(0)
        else:
            self.speak("No next item in playlist")

    def on_prev_item(self, event):
        if self.playlist_index - 1 >= 0:
            self.play_playlist_index(self.playlist_index - 1)
        elif self.repeat_mode == 1 and len(self.playlist) > 0:
            self.play_playlist_index(len(self.playlist) - 1)
        else:
            self.speak("No previous item in playlist")

    def on_volume_up(self, event):
        base_vol = self.player.audio_get_volume()
        if base_vol is None or base_vol < 0:
            base_vol = self.last_volume
        vol = min(200, base_vol + 5)
        self.last_volume = vol
        self.player.audio_set_volume(vol)
        self.speak(f"Volume {vol} percent")

    def on_volume_down(self, event):
        base_vol = self.player.audio_get_volume()
        if base_vol is None or base_vol < 0:
            base_vol = self.last_volume
        vol = max(0, base_vol - 5)
        self.last_volume = vol
        self.player.audio_set_volume(vol)
        self.speak(f"Volume {vol} percent")

    def on_toggle_mute(self, event):
        currently_muted = bool(self.player.audio_get_mute())
        new_mute_state = not currently_muted
        self.player.audio_set_mute(new_mute_state)
        
        if new_mute_state:
            self.speak("Muted")


if __name__ == '__main__':
    app = wx.App()
    frame = AsplayerWindow()
    frame.Show()

    media_arg = None
    for arg in sys.argv[1:]:
        clean_arg = arg.strip('"')
        if os.path.isfile(clean_arg) and clean_arg.lower().endswith(MEDIA_EXTENSIONS):
            media_arg = clean_arg
            break

    if media_arg:
        wx.CallAfter(frame.load_media, media_arg)

    app.MainLoop()