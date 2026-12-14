# equalizer_dialog.py
#
# SPDX-License-Identifier: GPL-3.0-or-later

from gettext import gettext as _

from gi.repository import Adw, Gtk

from .audio_player import (
    EQ_BANDS,
    EQ_MAX_DB,
    EQ_MIN_DB,
    EQ_PRESETS,
    Equalizer,
)


def _band_label(freq):
    return f"{freq // 1000}k" if freq >= 1000 else str(freq)


class EqualizerDialog(Adw.Dialog):
    __gtype_name__ = "EqualizerDialog"

    def __init__(self):
        super().__init__()
        self.set_title(_("Equalizer"))
        self.set_content_width(520)
        self._equalizer = Equalizer.get()
        self._scales = []
        self._updating = False

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(12)
        box.set_margin_bottom(18)
        box.set_margin_start(18)
        box.set_margin_end(18)

        if not self._equalizer.available:
            label = Gtk.Label(
                label=_("The GStreamer equalizer plugin is not installed."),
                wrap=True,
            )
            box.append(label)
        else:
            self._preset_names = [
                (_("Flat"), "flat"),
                (_("Bass boost"), "bass"),
                (_("Treble boost"), "treble"),
                (_("Rock"), "rock"),
                (_("Pop"), "pop"),
                (_("Electro"), "electro"),
                (_("Vocal"), "vocal"),
                (_("Custom"), None),
            ]
            preset_row = Gtk.Box(spacing=12)
            preset_row.append(Gtk.Label(label=_("Preset"), hexpand=True, xalign=0))
            self._preset_dropdown = Gtk.DropDown.new_from_strings(
                [name for name, _key in self._preset_names]
            )
            self._preset_dropdown.set_selected(
                self._preset_index_for_gains(self._equalizer.gains)
            )
            self._preset_dropdown.connect("notify::selected", self._on_preset_selected)
            preset_row.append(self._preset_dropdown)
            box.append(preset_row)

            bands = Gtk.Box(spacing=6, homogeneous=True)
            for band, freq in enumerate(EQ_BANDS):
                column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
                scale = Gtk.Scale.new_with_range(
                    Gtk.Orientation.VERTICAL, EQ_MIN_DB, EQ_MAX_DB, 0.5
                )
                scale.set_inverted(True)
                scale.set_size_request(-1, 180)
                scale.set_vexpand(True)
                scale.set_draw_value(False)
                scale.add_mark(0, Gtk.PositionType.RIGHT, None)
                scale.set_value(self._equalizer.gains[band])
                scale.set_tooltip_text(f"{freq} Hz")
                scale.connect("value-changed", self._on_band_changed, band)
                self._scales.append(scale)
                column.append(scale)
                column.append(Gtk.Label(label=_band_label(freq)))
                bands.append(column)
            box.append(bands)

            reset = Gtk.Button(label=_("Reset"), halign=Gtk.Align.END)
            reset.connect("clicked", self._on_reset)
            box.append(reset)

        header = Adw.HeaderBar()
        view = Adw.ToolbarView()
        view.add_top_bar(header)
        view.set_content(box)
        self.set_child(view)

    def _on_band_changed(self, scale, band):
        if self._updating:
            return
        self._equalizer.set_gain(band, scale.get_value())
        self._preset_dropdown.set_selected(
            self._preset_index_for_gains(self._equalizer.gains)
        )

    def _preset_index_for_gains(self, gains):
        for index, (_name, key) in enumerate(self._preset_names):
            if key is not None and all(
                abs(gain - preset_gain) < 1e-6
                for gain, preset_gain in zip(gains, EQ_PRESETS[key])
            ):
                return index
        return next(
            index for index, (_name, key) in enumerate(self._preset_names)
            if key is None
        )

    def _set_gains(self, gains):
        self._updating = True
        for scale, gain in zip(self._scales, gains):
            scale.set_value(gain)
        self._updating = False
        self._equalizer.set_gains(gains)

    def _on_preset_selected(self, dropdown, _param):
        if self._updating:
            return
        key = self._preset_names[dropdown.get_selected()][1]
        if key is not None:
            self._set_gains(EQ_PRESETS[key])

    def _on_reset(self, _button):
        self._preset_dropdown.set_selected(
            self._preset_index_for_gains(EQ_PRESETS["flat"])
        )
