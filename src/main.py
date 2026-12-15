# main.py
#
# Copyright 2024 Dean Birch
# Copyright 2026 Timo Westphal <actionschnitzel@guideos.de>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import logging
import os
import sys
import gi
from .client import NextcloudMusicClient
from .play_stats_dialog import PlayStatsDialog
from .upload_dialog import UploadDialog
from .equalizer_dialog import EqualizerDialog

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Gio, GLib, Adw
from .window import NextcloudmusicWindow
from .settings import NextcloudmusicSettingsWindow
from .mpris import MPRIS


class NextcloudmusicApplication(Adw.Application):
    """The main application singleton class."""

    _window = None
    _client = None

    def __init__(self, version):
        super().__init__(
            application_id="io.github.actionschnitzel.actiongroovenc",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )
        self.version = version
        self.create_action("quit", lambda *_: self.quit(), ["<primary>q"])
        self.create_action("about", self.on_about_action)
        self.create_action("preferences", self.on_preferences_action, ["<primary>p"])
        self.create_action("wrapped", self.on_wrapped_action)
        self.create_action("upload", self.on_upload_action, ["<primary>u"])
        self.create_action("equalizer", self.on_equalizer_action)
        # DE (2026-11-15): Register before window creation so the shortcuts window resolves it.
        self.set_accels_for_action("win.refresh", ["<Primary>r"])
        self.cookie = 0


    def do_activate(self):
        """Called when the application is activated.

        We raise the application's main window, creating it if
        necessary.
        """
        win = self.props.active_window
        if not win:
            win = NextcloudmusicWindow(application=self)
            self.register_window_actions(win)
            self.mpris = MPRIS(self)
            win.set_mpris(self.mpris)

        win.present()

        self._window = win
        self.update_client_credentials()

    def update_client_credentials(self):
        s = self._window.settings
        self._client = NextcloudMusicClient(self._window.settings)
        self._window.set_client(self._client)

        # If we've never logged in...
        if not self._client.initialized():
            self._window.welcome_description(_("Please login to a Nextcloud instance to use ActionGrooveNC."))
            return

        callback = self._window.update_collection
        self._window.welcome_restart_spinner()
        self._client.collection_async(callback)
        playlist_callback = self._window.update_playlists
        self._client.playlist_async(playlist_callback)

    def on_about_action(self, *args):
        """Callback for the app.about action."""
        about = Adw.AboutDialog(
            application_name="ActionGrooveNC",
            application_icon="io.github.actionschnitzel.actiongroovenc",
            comments=_("Linux client for Nextcloud Music"),
            developer_name="Timo Westphal",
            version=self.version,
            copyright=(
                "© 2024 Dean Birch\n"
                "© 2026 Timo Westphal\n\n"
                + _(
                    "This application comes with absolutely no warranty. "
                    "See the GNU General Public Licence, version 3 or later for details."
                )
            ),
        )
        # Translators: Replace "translator-credits" with your name/username, and optionally an email or URL.
        about.set_translator_credits(_("translator-credits"))
        about.set_issue_url("https://github.com/actionschnitzel/actiongroovenc/issues")
        about.present(self.props.active_window)


    def on_preferences_action(self, widget, _):
        """Callback for the app.preferences action."""
        settings = NextcloudmusicSettingsWindow()
        settings.present(self._window)

    def on_upload_action(self, widget, _parameter):
        if not self._window.is_logged_in():
            dialog = Adw.AlertDialog.new(_("Upload to Nextcloud"), _("Please log in before uploading."))
            dialog.add_response("close", _("Close"))
            dialog.present(self._window)
            return
        UploadDialog(self._client).present(self._window)

    def on_equalizer_action(self, widget, _parameter):
        EqualizerDialog().present(self._window)

    def register_window_actions(self, win):
        """Expose window and sub-widget callbacks as app actions for menus and shortcuts."""
        album_details = win.album_details_content
        album_tab = win.album_tab_details_content
        playlist = win.playlistdetails

        actions = [
            ("album_play_clicked", win.album_play_clicked),
            ("album_view_details_clicked", win.album_view_details_clicked),
            ("album_queue_add_end_clicked", win.album_queue_add_end_clicked),
            ("album_queue_add_next_clicked", win.album_queue_add_next_clicked),
            ("song_play_clicked", album_details.song_play_clicked),
            ("song_queue_add_end_clicked", album_details.song_queue_add_end_clicked),
            ("song_queue_add_next_clicked", album_details.song_queue_add_next_clicked),
            ("song_play_clicked_album_view", album_tab.song_play_clicked),
            ("song_queue_add_end_clicked_album_view", album_tab.song_queue_add_end_clicked),
            ("song_queue_add_next_clicked_album_view", album_tab.song_queue_add_next_clicked),
            ("song_play_clicked_playlist", playlist.song_play_clicked),
            ("song_queue_add_end_clicked_playlist", playlist.song_queue_add_end_clicked),
            ("song_queue_add_next_clicked_playlist", playlist.song_queue_add_next_clicked),
        ]
        string_actions = [
            ("song_add_to_playlist_album", album_details.song_add_to_playlist_clicked),
            ("song_add_to_playlist_album_view", album_tab.song_add_to_playlist_clicked),
            ("song_add_to_playlist_playlist", playlist.song_add_to_playlist_clicked),
        ]

        for name, callback in actions:
            self.create_action(name, callback)
        for name, callback in string_actions:
            self.create_string_action(name, callback)

    def create_action(self, name, callback, shortcuts=None):
        """Add an application action.

        Args:
            name: the name of the action
            callback: the function to be called when the action is
              activated
            shortcuts: an optional list of accelerators
        """
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if shortcuts:
            self.set_accels_for_action(f"app.{name}", shortcuts)

    def create_string_action(self, name, callback):
        """Add an application action taking a string parameter."""
        action = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
        action.connect("activate", callback)
        self.add_action(action)

    def quit(self):
        super().quit()
        # Update any changed settings
        self._window.settings.apply()

    def prevent_suspend(self):
        if self.cookie != 0:
            logging.debug("Already inhibiting suspend, returning")
            return

        self.cookie = self.inhibit(
            self._window,
            Gtk.ApplicationInhibitFlags.SUSPEND,
            "playing music"
        )
        if self.cookie != 0:
            logging.info("Successfully inhibited suspend.")
        else:
            logging.warning("FAILED to inhibit suspend")

    def allow_suspend(self):
        self.uninhibit(
            self.cookie
        )
        logging.info("Allowing suspend again")
        self.cookie = 0

    def on_wrapped_action(self, foo, bar):
        dialog = PlayStatsDialog(self._window.settings, self._client)
        dialog.present(self._window)


def main(version):
    """The application's entry point."""
    os.makedirs(NextcloudMusicClient.get_cache_dir(), exist_ok=True)
    logging.basicConfig(filename=os.path.join(NextcloudMusicClient.get_cache_dir(), "actiongroovenc.log"))
    logging.getLogger().addHandler(logging.StreamHandler())
    logging.getLogger().setLevel(logging.DEBUG)
    logging.debug(f"Logging under {NextcloudMusicClient.get_cache_dir()}")

    app = NextcloudmusicApplication(version)
    return app.run(sys.argv)
