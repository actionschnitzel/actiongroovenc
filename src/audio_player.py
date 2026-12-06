# audio_player.py
#
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import logging
import os
import weakref

import gi

gi.require_version("Gst", "1.0")
from gi.repository import Gio, GLib, GObject, Gst

Gst.init(None)

EQ_BANDS = [31, 62, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
EQ_MIN_DB = -12.0
EQ_MAX_DB = 12.0

EQ_PRESETS = {
    "flat": [0] * 10,
    "bass": [6, 5, 4, 2, 0, 0, 0, 0, 0, 0],
    "treble": [0, 0, 0, 0, 0, 1, 2, 4, 5, 6],
    "rock": [4, 3, 2, 0, -1, -1, 1, 3, 4, 4],
    "pop": [-1, 1, 3, 4, 3, 0, -1, -1, 1, 2],
    "electro": [5, 4, 1, -2, 2, 2, -2, 2, 4, 5],
    "vocal": [-2, -2, -1, 1, 3, 3, 2, 1, 0, -1],
}


class Equalizer:
    """Shared equalizer state that is applied to every active player."""

    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = Equalizer()
        return cls._instance

    def __init__(self):
        self.available = Gst.ElementFactory.find("equalizer-10bands") is not None
        self.gains = [0.0] * len(EQ_BANDS)
        self._players = weakref.WeakSet()
        self._path = os.path.join(
            GLib.get_user_config_dir(), "actiongroovenc", "equalizer.json"
        )
        self._load()

    def _load(self):
        try:
            with open(self._path) as f:
                gains = json.load(f)
            if isinstance(gains, list) and len(gains) == len(EQ_BANDS):
                self.gains = [
                    max(EQ_MIN_DB, min(EQ_MAX_DB, float(g))) for g in gains
                ]
        except (OSError, ValueError, TypeError):
            pass

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self._path), exist_ok=True)
            with open(self._path, "w") as f:
                json.dump(self.gains, f)
        except OSError as e:
            logging.warning(f"Could not save equalizer settings: {e}")

    def register(self, player):
        self._players.add(player)

    def unregister(self, player):
        self._players.discard(player)

    def set_gain(self, band, gain, save=True):
        self.gains[band] = max(EQ_MIN_DB, min(EQ_MAX_DB, float(gain)))
        for player in list(self._players):
            player.apply_equalizer()
        if save:
            self._save()

    def set_gains(self, gains):
        for band, gain in enumerate(gains):
            self.set_gain(band, gain, save=False)
        self._save()


class AudioPlayer(GObject.Object):
    """Small GStreamer player with the subset of Gtk.MediaFile that the app uses.
    Times are in microseconds like Gtk.MediaFile."""

    duration = GObject.Property(type=GObject.TYPE_INT64, default=0)
    seekable = GObject.Property(type=bool, default=False)
    ended = GObject.Property(type=bool, default=False)

    def __init__(self, filename=None):
        super().__init__()
        self._playing = False
        self._volume = 1.0
        self._eq = None
        self._last_position = 0
        self._pipeline = Gst.ElementFactory.make("playbin", None)
        self._pipeline.set_property("video-sink", Gst.ElementFactory.make("fakesink", None))

        equalizer = Equalizer.get()
        if equalizer.available:
            try:
                audio_filter = Gst.parse_bin_from_description(
                    "audioconvert ! equalizer-10bands name=eq ! audioconvert", True
                )
                self._eq = audio_filter.get_by_name("eq")
                self._pipeline.set_property("audio-filter", audio_filter)
            except GLib.Error as e:
                logging.warning(f"Could not create equalizer: {e}")
        equalizer.register(self)
        self.apply_equalizer()

        self._bus = self._pipeline.get_bus()
        self._bus.add_signal_watch()
        self._bus_handler = self._bus.connect("message", self._on_message)

        if filename:
            self._pipeline.set_property("uri", Gio.File.new_for_path(filename).get_uri())
            self._pipeline.set_state(Gst.State.PAUSED)

    @classmethod
    def new_for_filename(cls, filename):
        return cls(filename)

    def apply_equalizer(self):
        if not self._eq:
            return
        for band, gain in enumerate(Equalizer.get().gains):
            self._eq.set_property(f"band{band}", gain)

    def _on_message(self, bus, message):
        t = message.type
        if t == Gst.MessageType.EOS:
            self._playing = False
            self.props.ended = True
        elif t == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            logging.error(f"Playback error: {err.message} ({debug})")
            self._playing = False
        elif t in (Gst.MessageType.ASYNC_DONE, Gst.MessageType.DURATION_CHANGED):
            self._refresh_info()

    def _refresh_info(self):
        ok, duration = self._pipeline.query_duration(Gst.Format.TIME)
        if ok and duration > 0:
            self.props.duration = duration // 1000
        query = Gst.Query.new_seeking(Gst.Format.TIME)
        if self._pipeline.query(query):
            self.props.seekable = query.parse_seeking()[1]

    def play(self):
        self.props.ended = False
        self._playing = True
        self._pipeline.set_state(Gst.State.PLAYING)

    def pause(self):
        self._playing = False
        self._pipeline.set_state(Gst.State.PAUSED)

    def set_playing(self, playing):
        if playing:
            self.play()
        else:
            self.pause()

    def get_playing(self):
        return self._playing

    def get_ended(self):
        return self.props.ended

    def get_duration(self):
        return self.props.duration

    def is_seekable(self):
        return self.props.seekable

    def get_timestamp(self):
        ok, position = self._pipeline.query_position(Gst.Format.TIME)
        if ok:
            self._last_position = position // 1000
        return self._last_position

    def seek(self, timestamp):
        self._last_position = timestamp
        self._pipeline.seek_simple(
            Gst.Format.TIME,
            Gst.SeekFlags.FLUSH | Gst.SeekFlags.ACCURATE,
            max(0, timestamp) * 1000,
        )

    def set_volume(self, volume):
        self._volume = volume
        self._pipeline.set_property("volume", volume)

    def get_volume(self):
        return self._volume

    def stop(self):
        """Release the pipeline; the player cannot be used afterwards."""
        Equalizer.get().unregister(self)
        self._playing = False
        if self._bus_handler:
            self._bus.disconnect(self._bus_handler)
            self._bus_handler = None
            self._bus.remove_signal_watch()
        self._pipeline.set_state(Gst.State.NULL)
