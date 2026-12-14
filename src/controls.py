# controls.py
#
# Copyright 2024 Dean Birch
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

from gi.repository import Adw
from gi.repository import Gtk
from gi.repository import Gio, GObject, GLib
from html import escape
from .albumtile import AlbumTile
from .queueitem import QueueItem
from .client import NextcloudMusicClient, update_album_art
from html import escape


@Gtk.Template(resource_path="/io/github/actionschnitzel/actiongroovenc/gtk/controls.ui")
class Controls(Gtk.Box):
    __gtype_name__ = "Controls"

    # Child Widgets
    play_pause_button = Gtk.Template.Child("playpause")
    previous_button = Gtk.Template.Child("previous")
    next_button = Gtk.Template.Child("next")
    now_playing_label = Gtk.Template.Child("nowplaying")
    current_album_artist = Gtk.Template.Child("current_album_artist")
    volumebutton = Gtk.Template.Child("volumebutton")
    volumepopover = Gtk.Template.Child("volumepopover")
    volumescale = Gtk.Template.Child("volumescale")
    # Duration
    duration_label = Gtk.Template.Child("duration_label")
    max_duration_label = Gtk.Template.Child()
    cover = Gtk.Template.Child()
    duration_scale = Gtk.Template.Child()
    loading = Gtk.Template.Child()
    network_issue_icon = Gtk.Template.Child()
    # Now playing
    now_playing_box = Gtk.Template.Child()
    small_now_playing_area = Gtk.Template.Child()
    action_bar = Gtk.Template.Child()

    # Data refs
    _client = None
    _media = None
    _queue = None
    _window = None
    mpris = None

    # Signal handlers for disconnecting
    play_pause_handler_id = None
    next_handler_id = None
    previous_handler_id = None
    song_ended_handler_id = None
    volume_handler_id = None
    duration_handler_id = None
    seekable_handler_id = None

    def __init__(self):
        super().__init__()
        self.set_size_request(120, 80)
        update_album_art(self.cover)
        self.volumescale.set_range(0, 100)
        self.volumescale.set_increments(5,10)
        self.volumescale.set_size_request(150, 30)
        self.volumescale.connect("value-changed", self.volume_changed)
        self.queue_item = None
        self.queue_pos = -1
        self.duration_scale.set_size_request(150, 1)
        self.duration_scale.set_increments(1, 10)
        self.duration_scale.set_digits(0)
        self.duration_scale.connect("change-value", self.duration_value_changed)
        self._duration_max = 0
        self._seek_target = None
        self._seek_timeout = None
        self.timeout = None
        self.application = None
        # Now playing portrait/landscape logic
        self.shown = False
        self.portrait = False
        self.scrobbled = False

    def set_mpris(self, mpris):
        self.mpris = mpris

    def connections(self, client, media, queue, window):
        # Remove old connections
        if self.play_pause_handler_id:
            self.play_pause_button.disconnect(self.play_pause_handler_id)
        if self.next_handler_id:
            self.next_button.disconnect(self.next_handler_id)
        if self.previous_handler_id:
            self.previous_button.disconnect(self.previous_handler_id)
        if self._media and self.song_ended_handler_id:
            self._media.disconnect(self.song_ended_handler_id)
        if self._media and self.duration_handler_id:
            self._media.disconnect(self.duration_handler_id)
        if self._media and self.seekable_handler_id:
            self._media.disconnect(self.seekable_handler_id)
        if self.volume_handler_id:
            self.volumebutton.disconnect(self.volume_handler_id)

        self.volumescale.set_value(window.settings.get_int("volume"))

        # Connect new items
        self.play_pause_handler_id = self.play_pause_button.connect(
            "clicked", self.on_play_pause_button_pressed
        )
        self.next_handler_id = self.next_button.connect(
            "clicked", self.on_next_button_pressed
        )
        self.previous_handler_id = self.previous_button.connect(
            "clicked", self.on_previous_button_pressed
        )
        self.song_ended_handler_id = media.connect("notify::ended", self.song_ended)
        self.duration_handler_id = media.connect("notify::duration", self.media_duration_changed)
        self.seekable_handler_id = media.connect("notify::seekable", self.media_duration_changed)
        self.volume_handler_id = self.volumebutton.connect("clicked", self.volume_clicked)

        if self._seek_timeout:
            GLib.source_remove(self._seek_timeout)
            self._seek_timeout = None
        self._seek_target = None

        self._media = media
        self._client = client
        self._queue = queue
        self._window = window

        self._update_play_pause_sensitivity()
        queue.connect("items-changed", lambda *_: self._update_play_pause_sensitivity())

        if self._media.get_playing():
            self.play_pause_button.set_icon_name("media-playback-pause-symbolic")

        # Restore it to it's saved position
        self.volume_changed(self.volumescale)

    def _update_play_pause_sensitivity(self):
        self.play_pause_button.set_sensitive(self._queue.get_n_items() > 0)

    def on_play_pause_button_pressed(self, event):
        if not self._media:
            logging.debug("Not playing yet, ignoring play/pause")
            return
        logging.debug(
            f"play/pause pressed"
        )
        if self._media.get_playing():
            logging.info("Pausing")
            self._media.pause()
            self.application.allow_suspend()
            self.play_pause_button.set_icon_name("media-playback-start-symbolic")
        elif self._media.get_duration() > 0:
            logging.info("Play")
            self._media.play()
            self.application.prevent_suspend()
            self.play_pause_button.set_icon_name("media-playback-pause-symbolic")
        else:
            logging.debug("Likely no media loaded yet, no action from play/pause")
        self.mpris._on_playing_changed(None, None)

    def on_previous_button_pressed(self, event):
        if len(self._queue) == 0:
            logging.debug("Queue empty, ignoring previous button")
            return
        logging.debug("Previous button pressed")
        if self.queue_pos == 0:
            logging.info("No previous song, just replay the same one")
            current_song = self._queue[self.queue_pos]
            song_file = self._client.get_song(current_song.get_song_id())
            self._window.play_song(song_file, current_song.get_title())
            return

        current_song_queue_item = self._queue[self.queue_pos]
        previous_song_queue_item = self._queue[self.queue_pos - 1]

        previous_song_queue_item.set_now_playing(True)
        previous_song_queue_item.notify("now_playing")
        current_song_queue_item.set_now_playing(False)
        current_song_queue_item.notify("now_playing")
        logging.info(f"Try and play {previous_song_queue_item.get_title()}")
        self._client.get_song_async(previous_song_queue_item.get_song_id(), previous_song_queue_item.get_title(), self.prev_song_file_returned)
        self.start_loading()

    def prev_song_file_returned(self, source_object, result, user_data):
        self.increment_queue_pos(-1)
        self.finished_loading()
        if result.had_error():
            logging.error("Had an error, stop")
            self.network_issue_icon.set_visible(True)
            self.network_issue_icon.set_tooltip_text(self._client.last_error)
            return
        song_file = result.propagate_value().value
        self._window.play_song(song_file, self._client.song_title_last_callback)


    def on_next_button_pressed(self, event):
        if len(self._queue) == 0:
            logging.debug("Queue empty, ignoring next button")
            self.application.allow_suspend()
            return

        current_song_queue_item = self._queue[self.queue_pos]
        next_song_index = self.queue_pos + 1
        logging.info(f"Clicking next, currently in queue position {self.queue_pos} in a queue of length {len(self._queue)}")

        song_queue_item = None
        if next_song_index < len(self._queue):  # Then this is valid
            song_queue_item = self._queue[next_song_index]

        if not song_queue_item:
            logging.info("Reached end of queue, not playing new song.")
            self.play_pause_button.set_icon_name("media-playback-start-symbolic")
            self.application.allow_suspend()
            self.mpris._on_playing_changed(None, None)
            return

        current_song_queue_item.set_now_playing(False)
        current_song_queue_item.notify("now_playing")
        song_queue_item.set_now_playing(True)
        song_queue_item.notify("now_playing")

        self._client.get_song_async(song_queue_item.get_song_id(), song_queue_item.get_title(), self.next_song_file_returned)
        self.start_loading()

    def remove_current_item_and_play_next(self):
        if len(self._queue) == 0:
            logging.debug("Queue empty, ignoring next button")
            self.application.allow_suspend()
            return

        song_to_remove = self._queue[self.queue_pos]
        self._queue.remove(self.queue_pos)

        logging.info(f"Clicking next, currently in queue position {self.queue_pos} in a queue of length {len(self._queue)}")
        # Queue pos remains the same
        next_song_index = self.queue_pos

        song_queue_item = None
        if next_song_index < len(self._queue):  # Then this is valid
            song_queue_item = self._queue[next_song_index]

        if not song_queue_item:
            logging.info("Reached end of queue, not playing new song.")
            self.play_pause_button.set_icon_name("media-playback-start-symbolic")
            self.application.allow_suspend()
            self.mpris._on_playing_changed(None, None)
            return

        song_to_remove.set_now_playing(False)
        song_to_remove.notify("now_playing")
        song_queue_item.set_now_playing(True)
        song_queue_item.notify("now_playing")

        self._client.get_song_async(song_queue_item.get_song_id(), song_queue_item.get_title(), self.next_song_file_returned_no_increment)
        self.start_loading()

    def _next_song_file_returned(self, result, increment=1):
        self.increment_queue_pos(increment)
        self.finished_loading()

        logging.info(f"Got a new song file to play, at position {self.queue_pos} in queue of length {len(self._queue)}")

        if result.had_error():
            logging.error("Had an error, stop")
            self.network_issue_icon.set_visible(True)
            self.network_issue_icon.set_tooltip_text(self._client.last_error)
            return
        song_file = result.propagate_value().value
        self._window.play_song(song_file, self._client.song_title_last_callback)

    def next_song_file_returned(self, source_object, result, user_data):
        self._next_song_file_returned(result)

    def next_song_file_returned_no_increment(self, source_object, result, user_data):
        logging.info(f"Special case for receiving file, don't change pos of {self.queue_pos}")
        self._next_song_file_returned(result, increment=0)

    def set_now_playing(self, queue_item):
        self.shown = True
        self.action_bar.set_visible(True)
        self.scrobbled = False
        if self.portrait:
            self.small_now_playing_area.set_visible(True)
            current_width = self.get_size_request()[0]
            self.small_now_playing_area.set_size_request(current_width, 50)
        self.queue_resize()

        song_title = queue_item.title
        artist_title = self._client.artist_name_by_id[queue_item.artist_id]
        album_title = self._client.album_name_by_id[queue_item.album_id]
        update_album_art(
            self.cover,
            NextcloudMusicClient.get_cover_from_album_id(queue_item.album_id),
        )
        self.now_playing_label.set_text(song_title)
        self.current_album_artist.set_markup(f"{escape(artist_title)}: <i>{escape(album_title)}</i>")
        self.play_pause_button.set_icon_name("media-playback-pause-symbolic")
        # Duration
        if not self.timeout:
            self.timeout = GLib.timeout_add(250, self.update_duration, None)
        self.queue_item = queue_item
        self.duration_scale.set_visible(True)
        self._duration_max = 0
        self._update_duration_range()

    def update_duration(self, thing):
        # Get current timestamp in MICROseconds
        current_duration = self._media.get_timestamp()
        current_duration_seconds = max(0, current_duration / 1000000)
        time_string = QueueItem.duration_string_util(int(current_duration_seconds))

        if self.queue_item:
            self.duration_label.set_text(time_string)
        else:
            self.duration_label.set_text("")
        self._update_duration_range()
        if self._seek_target is None:
            self.duration_scale.set_value(current_duration_seconds)

        # At half way trigger a scrobble
        scrobble_duration = self._duration_max or (self.queue_item.duration if self.queue_item else 0)
        if self.queue_item and not self.scrobbled and current_duration_seconds > scrobble_duration / 2.0:
            logging.debug(f"Scrobble as over half way through song: {current_duration_seconds} / {scrobble_duration}")
            self.scrobbled = True  # Don't trigger twice
            self._client.scrobble_async(self.queue_item.get_track_id(), self)

        return True

    def _update_duration_range(self):
        if not self.queue_item or not self._media:
            return

        media_duration = self._media.get_duration()
        duration_seconds = (
            media_duration / 1000000
            if media_duration > 0
            else max(0, self.queue_item.duration)
        )
        if duration_seconds != self._duration_max:
            self._duration_max = duration_seconds
            self.duration_scale.set_range(0, duration_seconds)
            self.max_duration_label.set_text(
                QueueItem.duration_string_util(round(duration_seconds))
            )

        self.duration_scale.set_sensitive(
            duration_seconds > 0 and self._media.is_seekable()
        )

    def duration_value_changed(self, scale, scroll_type, value):
        if not self._media or not self._media.is_seekable():
            return False
        # Keep a margin before the end so seeking never ends the song
        value = max(0, min(value, max(0, self._duration_max - 1)))
        self._seek_target = value
        scale.set_value(value)
        # Debounce so dragging does not flood the pipeline with seeks
        if self._seek_timeout:
            GLib.source_remove(self._seek_timeout)
        self._seek_timeout = GLib.timeout_add(150, self._perform_seek)
        return True

    def _perform_seek(self):
        self._seek_timeout = None
        target = self._seek_target
        self._seek_target = None
        if target is None or not self._media:
            return False
        was_playing = self._media.get_playing()
        self._media.seek(round(target * 1000000))
        if was_playing and not self._media.get_playing():
            self._media.play()
        return False

    def media_duration_changed(self, media, _property):
        if media is self._media:
            self._update_duration_range()

    def song_ended(self, media, _property):
        if not media.get_ended():
            return
        logging.info("Song ended")
        self.on_next_button_pressed(None)

    def volume_clicked(self, event):
        self.volumepopover.set_size_request(100, 25)
        self.volumepopover.popup()

    def volume_changed(self, scale):
        value = scale.get_value()
        new_volume = value / 100
        if not self._media:
            # Being modified before welcome page dismissed
            return

        self._media.set_volume(new_volume)
        if value == 0:
            self.volumebutton.set_icon_name("audio-volume-muted")
        elif value < 40:
            self.volumebutton.set_icon_name("audio-volume-low")
        elif value < 70:
            self.volumebutton.set_icon_name("audio-volume-medium")
        else:
            self.volumebutton.set_icon_name("audio-volume-high")

        self._window.props.settings.set_int("volume", int(value))

    def is_playing(self):
        return self._media.get_playing()

    def set_queue_pos(self, queue_pos):
        self.queue_pos = queue_pos

    def increment_queue_pos(self, increment=1):
        if self.queue_pos < 0:
            logging.debug("Not initialized queue_pos yet")
            return
        self.queue_pos += increment

    def set_application(self, application):
        self.application = application

    def start_loading(self):
        self.loading.set_visible(True)
        self.network_issue_icon.set_visible(False)

    def finished_loading(self):
        self.loading.set_visible(False)


    def _detach_now_playing(self):
        parent = self.now_playing_box.get_parent()
        if parent is not None:
            parent.remove(self.now_playing_box)

    def go_big(self):
        logging.debug("Moving now playing to bottom left")
        current_width = self.get_size_request()[0]
        self._detach_now_playing()
        self.small_now_playing_area.set_visible(False)
        self.action_bar.pack_start(self.now_playing_box)
        self.queue_resize()
        self.portrait = False

    def go_small(self):
        logging.debug("Moving now playing above controls")
        current_width = self.get_size_request()[0]
        if self.shown:
            self.small_now_playing_area.set_visible(True)
            self.small_now_playing_area.set_size_request(current_width, 50)
        self._detach_now_playing()
        self.small_now_playing_area.set_center_widget(self.now_playing_box)
        self.queue_resize()
        self.portrait = True
