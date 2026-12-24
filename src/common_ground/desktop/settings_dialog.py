"""Asks for the two keys, and says where to get them."""

import tkinter as tk
from collections.abc import Callable

from common_ground.desktop import auth, settings
from common_ground.desktop.settings import Settings
from common_ground.desktop.theme import ERROR, RULE, SNOW, SOFT, Theme
from common_ground.desktop.widgets import Button, Field, Link, ScrollArea, Text

SPOTIFY_PAGE = "https://developer.spotify.com/dashboard"
LASTFM_PAGE = "https://www.last.fm/api/account/create"
WIDTH = 580


class SettingsDialog(tk.Toplevel):
    def __init__(
        self,
        root: tk.Tk,
        theme: Theme,
        current: Settings,
        on_saved: Callable[[Settings], None],
        open_url: Callable[[str], object],
    ) -> None:
        super().__init__(root, background=SNOW)
        self._theme = theme
        self._on_saved = on_saved
        self._open_url = open_url
        self.title("Settings")
        self.transient(root)
        self._area = ScrollArea(self, theme)
        self._actions = self._build_actions()
        self._actions.pack(side="bottom", fill="x")
        self._area.pack(side="top", fill="both", expand=True)

        self._form = tk.Frame(self._area.content, background=SNOW)
        self._form.pack(fill="x", padx=theme.px(24), pady=theme.px(20))
        self._build_intro()
        self.client_id = self._build_spotify(current.client_id)
        self.lastfm_key = self._build_lastfm(current.lastfm_key)
        self._lock_environment_keys()

        self.bind("<Escape>", lambda _: self.destroy())
        self.bind("<Return>", lambda _: self._save())
        self._place(root)
        # tkinter refuses to make a window modal before it is on the screen.
        self.bind("<Map>", lambda _: self.grab_set())
        self.client_id.entry.focus_set()

    def _build_intro(self) -> None:
        Text(self._form, "Settings", self._theme.title).pack(fill="x")
        self._paragraph("Common Ground needs two keys of your own. They stay on this computer.")

    def _build_spotify(self, value: str) -> "KeyField":
        self._section("Spotify")
        self._paragraph("You need Spotify Premium to get a Client ID.")
        self._paragraph("1. Open the dashboard, log in and create an app.")
        self._link("Open the Spotify dashboard", SPOTIFY_PAGE)
        self._paragraph("2. Give the app this redirect URI, and choose Web API.")
        self._build_redirect_uri()
        self._paragraph("3. Copy the app's Client ID and paste it here.")
        return self._key_field("Client ID", value)

    def _build_lastfm(self, value: str) -> "KeyField":
        self._section("Last.fm")
        self._paragraph("1. Fill in the form. Only the application name matters.")
        self._link("Get a Last.fm API key", LASTFM_PAGE)
        self._paragraph("2. Copy the API key and paste it here.")
        return self._key_field("API key", value)

    def _build_redirect_uri(self) -> None:
        row = tk.Frame(self._form, background=SNOW)
        row.pack(fill="x", pady=(self._theme.px(4), 0))
        Text(row, auth.REDIRECT_URI, self._theme.strong).pack(side="left", fill="x", expand=True)
        self.copy_button = Button(row, self._theme, "Copy", self._copy_redirect_uri, "snow")
        self.copy_button.pack(side="right")

    def _build_actions(self) -> tk.Frame:
        theme = self._theme
        bar = tk.Frame(self, background=SNOW, padx=theme.px(20), pady=theme.px(12))
        tk.Frame(self, background=RULE, height=theme.px(1)).pack(side="bottom", fill="x")
        self.sign_out_button = Button(bar, theme, "Sign out of Spotify", self._sign_out, "snow")
        self.sign_out_button.pack(side="left")
        if not auth.is_signed_in():
            self.sign_out_button.show("Not signed in to Spotify", enabled=False)
        self.save_button = Button(bar, theme, "Save", self._save, "dialog")
        self.save_button.pack(side="right")
        cancel = Button(bar, theme, "Cancel", self.destroy, "snow")
        cancel.pack(side="right", padx=theme.px(6))
        return bar

    def _section(self, title: str) -> None:
        space = self._theme.px(20), self._theme.px(2)
        Text(self._form, title, self._theme.heading).pack(fill="x", pady=space)

    def _paragraph(self, text: str) -> None:
        space = self._theme.px(6), 0
        Text(self._form, text, self._theme.text).pack(fill="x", pady=space)

    def _link(self, text: str, url: str) -> None:
        link = Link(self._form, self._theme, text, lambda: self._open_url(url))
        link.pack(anchor="w", padx=self._theme.px(10))

    def _key_field(self, label: str, value: str) -> "KeyField":
        field = KeyField(self._form, self._theme, label, value)
        field.pack(fill="x", pady=(self._theme.px(10), 0))
        return field

    def _lock_environment_keys(self) -> None:
        for name in settings.set_by_environment():
            field: KeyField = getattr(self, name)
            field.lock(f"Set by the environment variable {settings.ENVIRONMENT[name]}.")

    def _copy_redirect_uri(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(auth.REDIRECT_URI)
        self.copy_button.show("Copied", enabled=True)

    def _sign_out(self) -> None:
        auth.sign_out()
        self.sign_out_button.show("Signed out", enabled=False)

    def _save(self) -> None:
        typed = Settings(self.client_id.value, self.lastfm_key.value)
        self.client_id.complain("" if typed.client_id else "Paste your Client ID here.")
        self.lastfm_key.complain("" if typed.lastfm_key else "Paste your Last.fm API key here.")
        if not typed.complete:
            first_empty = self.lastfm_key if typed.client_id else self.client_id
            first_empty.entry.focus_set()
            return
        try:
            settings.save(typed)
        except OSError:
            self.lastfm_key.complain(f"Couldn't save to {settings.config_dir()}.")
            return
        self.destroy()
        self._on_saved(typed)

    def _place(self, root: tk.Tk) -> None:
        """Fit the dialog to its text, but never make it taller than the screen."""
        px = self._theme.px
        width = min(px(WIDTH), root.winfo_screenwidth())
        self.minsize(min(px(420), width), px(320))
        self.geometry(f"{width}x{px(320)}")
        self.update_idletasks()  # Text wraps only once it has a width.
        self.update_idletasks()
        wanted = self._area.content.winfo_reqheight() + self._actions.winfo_reqheight() + px(1)
        height = min(wanted, root.winfo_screenheight() - px(80))
        x = root.winfo_rootx() + (root.winfo_width() - width) // 2
        self.geometry(f"{width}x{height}+{max(0, x)}+{max(0, root.winfo_rooty())}")


class KeyField(tk.Frame):
    """A label, a field, and room for what is wrong with it."""

    def __init__(self, parent: tk.Misc, theme: Theme, label: str, value: str) -> None:
        super().__init__(parent, background=SNOW)
        Text(self, label, theme.strong).pack(fill="x", pady=(0, theme.px(4)))
        self.entry = Field(self, theme)
        self.entry.insert(0, value)
        self.entry.pack(fill="x")
        self._note = Text(self, "", theme.text, ERROR)

    @property
    def value(self) -> str:
        return self.entry.get().strip()

    def complain(self, message: str) -> None:
        self._show_note(message, ERROR)

    def lock(self, reason: str) -> None:
        self.entry.configure(state="disabled")
        self._show_note(reason, SOFT)

    def _show_note(self, message: str, colour: str) -> None:
        self._note.configure(text=message, foreground=colour)
        if message:
            self._note.pack(fill="x")
        else:
            self._note.pack_forget()
