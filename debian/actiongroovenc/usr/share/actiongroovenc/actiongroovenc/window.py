# window.py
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
import random
import os.path
from html import escape
from gettext import gettext as _

from gi.repository import Adw
from gi.repository import Gtk
from gi.repository import Gio, GObject
from .albumtile import AlbumTile
from .queueitem import QueueItem
from .controls import Controls
from .audio_player import AudioPlayer
from .artist import ArtistItem
from .album_header import AlbumHeader
from .albumlistitem import AlbumListItem
from .playlist_row import PlaylistRow
from .playlist_header import PlaylistHeader
from .song_row import SongRow
from .queue_page import QueuePage
from .nextcloud_login_dialog import NextcloudLoginDialog


_BACKGROUND_CSS = (
    ".album-details-bg { background-color: @view_bg_color; }\n"
    ".login-bg { background-color: @view_bg_color; }\n"
    ".queue-separator { background-color: alpha(currentColor, 0.15); }\n"
    ".screenshot-cover { background-image: linear-gradient(to bottom, #4936a8, #df7295); }\n"
    ".shiny-play { background-image: linear-gradient(to bottom, alpha(white, 0.45) 0%, alpha(white, 0.1) 48%, alpha(white, 0.0) 52%, alpha(black, 0.12) 100%); box-shadow: inset 0 1px 0 alpha(white, 0.7), inset 0 -1px 0 alpha(white, 0.25), 0 2px 6px alpha(black, 0.3); border: 1px solid alpha(white, 0.35); }\n"
    "button.suggested-action.shiny-play:disabled { background-color: alpha(currentColor, 0.2); background-image: none; box-shadow: none; border: none; opacity: 1; color: alpha(currentColor, 0.5); }\n"
    "button.circular.round-control { border-radius: 999px; padding: 0; margin: 0; min-width: 42px; min-height: 42px; }"
)


@Gtk.Template(resource_path="/io/github/actionschnitzel/actiongroovenc/gtk/window.ui")
class NextcloudmusicWindow(Adw.ApplicationWindow):
    """Main window"""

    __gtype_name__ = "NextcloudmusicWindow"

    def _apply_background_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_string(_BACKGROUND_CSS)
        Gtk.StyleContext.add_provider_for_display(
            self.get_display(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

    # Widgets
    album_view = Gtk.Template.Child("albumview")
    artist_sidebar = Gtk.Template.Child("artist_sidebar")
    album_sidebar = Gtk.Template.Child("album_sidebar")
    album_details_content = Gtk.Template.Child("album_details_content")
    queue_page = Gtk.Template.Child("queuepage")
    split_view = Gtk.Template.Child("split_view")
    queue_toggle = Gtk.Template.Child("queue_toggle")
    controls = Gtk.Template.Child("controls")
    album_click_menu = Gtk.Template.Child("album_click_menu")
    playlist_view = Gtk.Template.Child("playlistview")
    welcome_view = Gtk.Template.Child("welcomepage")
    welcome_login_button = Gtk.Template.Child()
    status_toast = Gtk.Template.Child("status_toast")
    welcome_status_page = Gtk.Template.Child()
    welcome_retry_button = Gtk.Template.Child()
    welcome_spinner = Gtk.Template.Child()

    artist_nav_1 = Gtk.Template.Child("artist_nav_1")
    artist_nav_2 = Gtk.Template.Child("artist_nav_2")
    artist_nav_3 = Gtk.Template.Child("artist_nav_3")
    outer_artist_split = Gtk.Template.Child("outer_artist_split")
    #inner_artist_split = Gtk.Template.Child("inner_artist_split")
    album_navigation = Gtk.Template.Child("album_navigation")
    album_navigation_page = Gtk.Template.Child("album_navigation_page")
    header_back_button = Gtk.Template.Child("header_back_button")
    album_tab_button = Gtk.Template.Child("album_tab_button")
    artist_tab_button = Gtk.Template.Child("artist_tab_button")
    playlist_tab_button = Gtk.Template.Child("playlist_tab_button")
    album_tab_details = Gtk.Template.Child("album_tab_details")
    album_tab_details_content = Gtk.Template.Child("album_tab_details_content")


    playlist_nav_view = Gtk.Template.Child()
    playlist_details_page = Gtk.Template.Child()
    playlist_list_page = Gtk.Template.Child()
    playlistdetails = Gtk.Template.Child()

    stack = Gtk.Template.Child("stack")
    album_stack = Gtk.Template.Child("album_stack")
    playlist_stack = Gtk.Template.Child("playlist_stack")
    artist_stack = Gtk.Template.Child("artist_stack")
    breaker = Gtk.Template.Child()
    breaker2 = Gtk.Template.Child()
    fake_stack = Gtk.Template.Child()
    main_search = Gtk.Template.Child()

    # Data objects
    _settings = None
    _client = None
    _media = None
    _queue = None
    _songs = None
    mpris = None

    _album_selected = None
    _search_text = ""

    def __init__(self, **kwargs):
        """Standard constructor for the window, initialize things, and get the settings"""
        super().__init__(**kwargs)
        self._apply_background_css()
        self.application = kwargs['application']
        # DE (2026-11-14): Share one disabled-until-ready action between menu and shortcut.
        self.refresh_action = Gio.SimpleAction.new("refresh", None)
        self.refresh_action.set_enabled(False)
        self.refresh_action.connect("activate", self._do_refresh)
        self.add_action(self.refresh_action)
        self._settings = Gio.Settings.new("io.github.actionschnitzel.actiongroovenc")
        self._queue = Gio.ListStore()
        self._songs = Gtk.ListStore(str, str, str, QueueItem)
        self._media = AudioPlayer()
        self._artists = Gio.ListStore()
        self._selected_artist_content = Gio.ListStore()
        self._artist_albums = Gio.ListStore()
        self.breaker.connect("apply", self.go_small)
        self.breaker2.connect("apply", self.go_big)
        self._setup_tab_button(self.album_stack, "albums", self.album_tab_button)
        self._setup_tab_button(self.artist_stack, "artist", self.artist_tab_button)
        self._setup_tab_button(self.playlist_stack, "playlists", self.playlist_tab_button)
        self.header_back_button.connect("clicked", self._on_back_clicked)
        self.stack.connect("notify::visible-child-name", self._update_back_button)
        for nav in (self.album_navigation, self.outer_artist_split, self.playlist_nav_view):
            nav.connect("notify::visible-page", self._update_back_button)
        self._update_back_button()
        self.queue_toggle.bind_property("active", self.split_view, "show-sidebar",
                                        GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE)
        self.__logged_in = False

    def apply(self):
        """
        Need to keep this visible initially so that when the breakpoint is triggered,
        there is more than one item visible, or the switcher_bar remains hidden forever.
        Also hooked up to being larger than a certain amount to hide the fake one for the same reason
        """
        self.fake_stack.props.visible = False

    def go_big(self, _):
        self.apply()
        self.controls.go_big()

    def go_small(self, _):
        self.apply()
        self.controls.go_small()

    def _setup_tab_button(self, page_child, tab_name, tab_button):
        """Bind a tab button to its stack page and keep it in sync with the visible tab."""
        page_child.bind_property("visible", tab_button, "visible", GObject.BindingFlags.SYNC_CREATE)
        tab_button.connect("toggled", lambda b: b.get_active() and self.stack.set_visible_child_name(tab_name))
        self.stack.connect("notify::visible-child-name",
                           lambda *_: tab_button.set_active(self.stack.props.visible_child_name == tab_name))

    def _active_navigation(self):
        """Return the navigation view and its root page for the visible tab."""
        name = self.stack.props.visible_child_name
        return {
            "albums": (self.album_navigation, self.album_navigation_page),
            "artist": (self.outer_artist_split, self.artist_nav_1),
            "playlists": (self.playlist_nav_view, self.playlist_list_page),
        }.get(name, (None, None))

    def _update_back_button(self, *_):
        nav, root_page = self._active_navigation()
        self.header_back_button.set_sensitive(nav is not None and nav.props.visible_page is not root_page)

    def _on_back_clicked(self, _):
        nav, _root = self._active_navigation()
        if nav is not None:
            nav.pop()

    def set_mpris(self, mpris):
        self.mpris = mpris
        self.controls.set_mpris(mpris)
        self.controls.set_application(self.application)

    def set_client(self, client):
        """Connections created to link everything.
        Touches album view, queue view, media controls"""
        self._client = client
        logging.debug("Setting client")
        # We like Albums
        if not self.album_view.props.factory:
            album_item_factory = Gtk.SignalListItemFactory()
            album_item_factory.connect("setup", self._setup_list_item)
            album_item_factory.connect("bind", self._bind_list_item)
            self.album_view.props.factory = album_item_factory
        if not self.album_view.props.model:
            self._album_filter = Gtk.CustomFilter.new(lambda item, *_: self._album_matches(item))
            filtered_albums = Gtk.FilterListModel.new(client.albums, self._album_filter)
            selection_model = Gtk.MultiSelection.new(filtered_albums)
            self.album_view.props.model = selection_model
            self.album_view.connect("activate", self.album_clicked)

        # TODO ok this is too much, split out each tab into a separate class

        # Queue page
        self.queue_page.set_client(self._client)
        self.queue_page.set_queue(self._queue)
        self.queue_page.set_controls(self.controls)
        self.queue_page.set_window(self)

        # Artist Sidebar
        artist_sidebar_factory = Gtk.SignalListItemFactory()
        artist_sidebar_factory.connect("setup", self._setup_artist_sidebar_list_item)
        artist_sidebar_factory.connect("bind", self._bind_artist_sidebar_list_item)
        self.artist_sidebar.props.factory = artist_sidebar_factory
        self._artist_filter = Gtk.CustomFilter.new(lambda item, *_: self._artist_matches(item))
        self.main_search.connect("search-changed", self._on_search_changed)
        self.stack.connect("notify::visible-child-name", self._on_tab_changed)
        filtered_artists = Gtk.FilterListModel.new(self._artists, self._artist_filter)
        selection_model = Gtk.MultiSelection.new(filtered_artists)
        self.artist_sidebar.props.model = selection_model
        self.artist_sidebar.connect("activate", self.artist_clicked)
        # Selected artist Album content
        album_sidebar_factory = Gtk.SignalListItemFactory()
        album_sidebar_factory.connect("setup", self._setup_album_sidebar_list_item)
        album_sidebar_factory.connect("bind", self._bind_album_sidebar_list_item)
        self.album_sidebar.props.factory = album_sidebar_factory
        selection_model = Gtk.MultiSelection.new(self._artist_albums)
        self.album_sidebar.props.model = selection_model
        self.album_sidebar.connect("activate", self.album_sidebar_clicked)
        # Artist Coontent
        self.album_details_content.play_button.connect("clicked", self.artist_album_play_clicked_artist_view)
        self.album_details_content.append_button.connect("clicked", self.artist_album_append_clicked_artist_view)
        self.album_details_content.append_next_button.connect("clicked", self.artist_album_append_next_clicked_artist_view)
        self.album_details_content.set_window(self)
        self.album_tab_details_content.play_button.connect("clicked", self.artist_album_play_clicked_album_view)
        self.album_tab_details_content.append_button.connect("clicked", self.artist_album_append_clicked_album_view)
        self.album_tab_details_content.append_next_button.connect("clicked", self.artist_album_append_next_clicked_album_view)
        self.album_tab_details_content.set_window(self)
        self.album_tab_details_content.set_album_view()

        # Playlist page
        playlist_item_factory = Gtk.SignalListItemFactory()
        playlist_item_factory.connect("setup", self._setup_playlist_list_item)
        playlist_item_factory.connect("bind", self._bind_playlist_list_item)
        self.playlist_view.props.factory = playlist_item_factory
        playlist_selection_model = Gtk.MultiSelection.new(client.playlists)
        self.playlist_view.props.model = playlist_selection_model
        self.playlist_view.connect("activate", self.playlist_clicked)
        self.playlistdetails.play_button.connect("clicked", self.playlist_play_clicked)
        self.playlistdetails.append_button.connect("clicked", self.playlist_append_clicked)
        self.playlistdetails.append_next_button.connect("clicked", self.playlist_append_next_clicked)

        # Controls (next, previous, play/pause, now playing etc)
        self.controls.connections(self._client, self._media, self._queue, self)

    @GObject.Property(type=Gio.Settings, flags=GObject.ParamFlags.READABLE)
    def settings(self):
        return self._settings

    def welcome_description(self, description, allow_login=True, allow_retry=False):
        self.welcome_status_page.set_description(description)
        self.welcome_retry_button.set_visible(allow_retry)
        self.welcome_login_button.set_visible(allow_login)
        self.welcome_spinner.set_visible(False)
        self.fake_stack.props.visible = False

    def welcome_restart_spinner(self):
        self.welcome_retry_button.set_visible(False)
        self.welcome_login_button.set_visible(False)
        self.welcome_spinner.set_visible(True)
        self.welcome_status_page.set_description(_("Retrieving collection..."))

    def update_collection(self, source_object, result, user_data):
        """Updates the collection view.
        """
        collection = result.propagate_value().value
        self.fake_stack.props.visible = False

        if isinstance(collection, str):
            if self.__logged_in:
                # DE (2026-11-12): Report refresh failures without discarding the current library.
                self.status_toast.add_toast(Adw.Toast(title=escape(collection)))
                self.refresh_action.set_enabled(True)
                return
            # We encountered an error, and we've been handed the error not the collection
            self.status_toast.add_toast(Adw.Toast(title=escape(collection)))
            self.__logged_in = False
            self.welcome_retry_button.set_visible(True)
            self.welcome_login_button.set_visible(True)
            self.welcome_spinner.set_visible(False)
            self.welcome_status_page.set_description(_("Error retrieving library, check connection and retry, or login again."))

            return
        # DE (2026-11-12): Preserve the active tab and rebuild artists without duplicates.
        was_logged_in = self.__logged_in
        self.__logged_in = True

        # Hide welcome view
        self.welcome_view.props.visible = False
        self.album_stack.props.visible = True
        self.playlist_stack.props.visible = True
        self.artist_stack.props.visible = True
        # DE (2026-11-14): Enable refresh only once the library is ready.
        self.refresh_action.set_enabled(True)
        if not was_logged_in:
            self.stack.props.visible_child_name = "albums"

        self._songs.clear()
        self._artists.remove_all()

        for artist in sorted(collection, key=self.get_artist_name):
            artist_string = artist["name"]
            artist_id = artist["id"]
            artist_list_item = ArtistItem(artist_string, artist_id)
            self._artists.append(artist_list_item)
            for album in sorted(artist["albums"], key=self.get_artist_name):
                album_string = album["name"]
                album_id = album["id"]
                for song in sorted(album["tracks"], key=self.get_track_number):
                    song_string = song["title"]
                    song_id = list(song["files"].values())[0]
                    song_item = QueueItem(song_string, song_id, album_id, artist_id)
                    song_item.set_track_id(song['id'])
                    song_item.set_duration(song['length'])
                    self._songs.append([artist_string, album_string, song_string, song_item])
        logging.info(f"we have {len(self._songs)} songs")

        logging.info(f"We have {len(self._artists)} artists")

    def get_artist_name(self, thing):
        return thing['name'].lower()
    def get_track_number(self, thing):
        disk = thing.get('disk', 1) or 1
        number = thing.get('number', 1) or 1
        return f"{disk:02d}_{number:02d}"


    ##############
    # Album view #
    ##############

    def _setup_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        """Creates UI elements for album view"""
        list_item.props.child = AlbumTile()

    def _bind_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        """Populates the UI elements for album view.
        Recalled if widget is updated, hence multiple branches depending on current stage
        """
        album_list_item = list_item.props.item
        album_widget = list_item.props.child
        album_widget.set_album(album_list_item)
        album_list_item.set_widget(album_widget)
        cover = self._client.get_cover(album_list_item)
        if cover and os.path.exists(cover):
            album_widget.set_cover(cover)
        else:
            self._client.download_cover_async(
                album_list_item.album_id, album_list_item.cover_url, album_widget
            )

    def _album_matches(self, album):
        text = self._search_text.lower()
        return not text or text in f"{album.artist} {album.album}".lower()

    def _artist_matches(self, artist):
        text = self._search_text.lower()
        return not text or text in artist.artist.lower()

    def _active_filter(self):
        return self._artist_filter if self.stack.props.visible_child_name == "artist" else self._album_filter

    def _on_search_changed(self, entry):
        self._search_text = entry.get_text().strip()
        self._active_filter().changed(Gtk.FilterChange.DIFFERENT)

    def _on_tab_changed(self, *_):
        page = self.stack.props.visible_child_name
        self.main_search.set_visible(page in ("albums", "artist"))
        self._active_filter().changed(Gtk.FilterChange.DIFFERENT)

    def album_clicked(self, event, album_id):
        self._album_selected = album_id
        album_tile = event.get_model()[album_id].widget
        album_details = self._client.album_details(album_tile.album)
        self.album_view_details_clicked(None, None)

    def album_play_clicked(self, event, something):
        """Connected to activate signal from AlbumTile.
        A single click currently activates this and will attempt to play that album
        """
        album_index = self._album_selected
        album = self.album_view.props.model.get_item(album_index)
        self.album_play_clicked_generic(album, self.album_tab_details_content)

    def album_play_clicked_generic(self, album, source):
        album_id = album.album_id
        logging.info(f"Clicked play on album '{album.album}' from artist {album.artist}")
        album_details = self._client.album_details(album)
        artist_id = self._client.get_artist_id_for_album_list_item(album)

        # Tracks are not ordered in the json output
        sorted_tracks = self.sorted_or_shuffled(album_details["tracks"], source)

        # GOTCHA songs contain an ID and each file (for which I've only seen one) has an ID
        # we need that file ID, which makes this look quite ugly
        song_id = list(sorted_tracks[0]["files"].values())[0]
        song_name = sorted_tracks[0]["title"]
        self._queue.remove_all()
        for song in sorted_tracks:
            queued_song_id = list(song["files"].values())[0]
            song_item = QueueItem(song["title"], queued_song_id, album_id, artist_id)
            song_item.set_track_id(song['id'])
            song_item.set_duration(song['length'])
            if queued_song_id == song_id:
                song_item.set_now_playing(True)
            self._queue.append(song_item)

        self.controls.set_queue_pos(0)
        self._client.get_song_async(song_id, song_name, self.song_file_returned)
        self.controls.start_loading()


    def album_view_details_clicked(self, event, something):
        album_index = self._album_selected
        album = self.album_view.props.model.get_item(album_index)
        album_id = album.album_id
        logging.info(f"Clicked on album {album.album}")
        self.album_tab_details_content.set_album(album)

        self.album_tab_details_content.set_tracks(album.tracks)
        cover = self._client.get_cover(album)
        if cover and os.path.exists(cover):
            self.album_tab_details_content.set_cover(self._client.get_cover(album))
        else:
            self._client.download_cover_async(
                album.album_id, album.cover_url, self.album_tab_details_content
            )
        # FIXME actually probably want this as a page inside the album cover to make the nav work
        self.album_navigation.push(self.album_tab_details)

    def album_queue_add_end_clicked(self, event, something):
        album_index = self._album_selected
        album = self.album_view.props.model.get_item(album_index)
        self.album_queue_add_end_clicked_generic(album, self.album_tab_details_content)

    def album_queue_add_end_clicked_generic(self, album, source):
        if len(self._queue) == 0:
            logging.debug("Add to end of queue is identical to play when no queue: rerouting...")
            self.album_play_clicked_generic(album, source)
            return

        album_id = album.album_id
        logging.info(f"Clicked add to end of queue on album '{album.album}' from artist {album.artist}")
        album_details = self._client.album_details(album)
        artist_id = self._client.get_artist_id_for_album_list_item(album)

        # Tracks are not ordered in the json output
        sorted_tracks = self.sorted_or_shuffled(album_details["tracks"], source)

        # GOTCHA songs contain an ID and each file (for which I've only seen one) has an ID
        # we need that file ID, which makes this look quite ugly
        for song in sorted_tracks:
            queued_song_id = list(song["files"].values())[0]
            song_item = QueueItem(song["title"], queued_song_id, album_id, artist_id)
            song_item.set_track_id(song['id'])
            song_item.set_duration(song['length'])
            self._queue.append(song_item)

    def album_queue_add_next_clicked(self, event, something):
        album_index = self._album_selected
        album = self.album_view.props.model.get_item(album_index)
        source = self.album_tab_details_content
        self.album_queue_play_next_generic(album, source)

    def album_queue_play_next_generic(self, album, source):
        album_id = album.album_id
        if len(self._queue) == 0:
            logging.info("Add to next in queue is identical to play when no queue: rerouting...")
            self.album_play_clicked_generic(album, source)
            return

        logging.info(f"Clicked add to end of queue on album '{album.album}' from artist {album.artist}")
        album_details = self._client.album_details(album)
        artist_id = self._client.get_artist_id_for_album_list_item(album)

        # Tracks are not ordered in the json output
        sorted_tracks = self.sorted_or_shuffled(album_details["tracks"], source)

        for song in reversed(sorted_tracks):
            queued_song_id = list(song["files"].values())[0]
            song_item = QueueItem(song["title"], queued_song_id, album_id, artist_id)
            song_item.set_track_id(song['id'])
            song_item.set_duration(song['length'])
            self._queue.insert(self.controls.queue_pos+1, song_item)

    def sorted_or_shuffled(self, tracks, from_view):
        if from_view.add_play_order.get_active_name() == "shuffle":
            return random.sample(tracks, len(tracks))
        else:
            return sorted(tracks, key=self.get_track_number)


    ##################
    # Artist Sidebar #
    ##################

    def _setup_artist_sidebar_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        """Generate UI"""
        list_item.props.child = Gtk.Label()
        list_item.props.child.set_margin_start(10)


    def _bind_artist_sidebar_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        artist_list_item = list_item.props.item
        artist_label = list_item.props.child
        artist_label.set_label(artist_list_item.artist)
        artist_label.set_halign(Gtk.Align.START)

    def artist_clicked(self, artist_list_id, list_number):
        artist = artist_list_id.get_model().get_item(list_number)
        logging.debug(f"Clicked on artist {artist.artist}")
        self._artist_albums.remove_all()
        artist_collection = self._client.artist_details(artist)
        for album in artist_collection['albums']:
            # TODO retrieve this? I'm sure I left one of these lying around somewhere
            album_list_item = AlbumListItem(
                    artist.artist, album['name'], album['cover'], album['id']
            )
            album_list_item.set_collection(album)
            self._artist_albums.append(album_list_item)
        #help(self.outer_artist_split)
        self.outer_artist_split.push(self.artist_nav_2)


    def _setup_album_sidebar_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        """Generate UI"""
        list_item.props.child = Gtk.Label()
        list_item.props.child.set_margin_start(10)


    def _bind_album_sidebar_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        album_list_item = list_item.props.item
        album_label = list_item.props.child
        album_label.set_label(album_list_item.album)
        album_label.set_halign(Gtk.Align.START)

    def album_sidebar_clicked(self, artistalbum_list_id, list_number):
        logging.debug("clicked album sidebar")
        album = self._artist_albums[list_number]
        logging.debug(f"Clicked on album {album.album}")
        self.album_details_content.set_album(album)

        self.album_details_content.set_tracks(album.tracks)
        cover = self._client.get_cover(album)
        if cover and os.path.exists(cover):
            self.album_details_content.set_cover(self._client.get_cover(album))
        else:
            self._client.download_cover_async(
                album.album_id, album.cover_url, self.album_details_content
            )
        self.outer_artist_split.push(self.artist_nav_3)

    def artist_album_play_clicked_artist_view(self, _):
        album = self.album_details_content.album
        source = self.album_details_content
        return self.artist_album_play_clicked(album, source)

    def artist_album_play_clicked_album_view(self, _):
        album = self.album_tab_details_content.album
        source = self.album_tab_details_content
        return self.artist_album_play_clicked(album, source)

    def artist_album_play_clicked(self, album, source):
        album_details = self._client.album_details(album)
        album_id = album_details['id']
        artist_id = self._client.get_artist_id_for_album_list_item(album)

        # Tracks are not ordered in the json output
        sorted_tracks = self.sorted_or_shuffled(album_details["tracks"], source)

        # GOTCHA songs contain an ID and each file (for which I've only seen one) has an ID
        # we need that file ID, which makes this look quite ugly
        song_id = list(sorted_tracks[0]["files"].values())[0]
        song_name = sorted_tracks[0]["title"]
        self._queue.remove_all()
        for song in sorted_tracks:
            queued_song_id = list(song["files"].values())[0]
            song_item = QueueItem(song["title"], queued_song_id, album_id, artist_id)
            song_item.set_track_id(song['id'])
            song_item.set_duration(song['length'])
            if queued_song_id == song_id:
                song_item.set_now_playing(True)
            self._queue.append(song_item)
        self.controls.set_queue_pos(0)
        self._client.get_song_async(song_id, song_name, self.song_file_returned)
        self.controls.start_loading()

    def artist_album_append_clicked_artist_view(self, _):
        album = self.album_details_content.album
        source = self.album_details_content
        self.album_queue_add_end_clicked_generic(album, source)

    def artist_album_append_clicked_album_view(self, _):
        album = self.album_tab_details_content.album
        source = self.album_tab_details_content
        self.album_queue_add_end_clicked_generic(album, source)

    def artist_album_append_next_clicked_artist_view(self, _):
        album = self.album_details_content.album
        source = self.album_details_content
        self.album_queue_play_next_generic(album, source)

    def artist_album_append_next_clicked_album_view(self, _):
        album = self.album_tab_details_content.album
        source = self.album_tab_details_content
        self.album_queue_play_next_generic(album, source)


    #################
    # Playlist view #
    #################

    def _setup_playlist_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        """Creates UI elements for album view"""
        list_item.props.child = PlaylistRow()

    def _bind_playlist_list_item(
        self, factory: Gtk.SignalListItemFactory, list_item: Gtk.ListItem
    ) -> None:
        """Populates the UI elements for album view.
        Recalled if widget is updated, hence multiple branches depending on current stage
        """
        playlist_list_item = list_item.props.item
        playlist_widget = list_item.props.child
        playlist_widget.set_playlist(playlist_list_item)

    def playlist_clicked(self, event, playlist_id):
        playlist = self._client.playlists[playlist_id]
        playlist_name = playlist.playlist_name
        logging.debug(f"Clicked playlist {playlist_name}")
        self.playlistdetails.set_playlist(playlist)
        track_ids = self.playlistdetails.get_track_ids()
        self.playlistdetails.set_window(self)
        tracks = []
        for track in track_ids:
            tracks.append(self._client.get_track_from_id(track))
        self.playlistdetails.set_tracks(tracks)
        self._client.download_playlist_cover_async(playlist.playlist_id, playlist.cover, self.playlistdetails)
        self.playlist_nav_view.push(self.playlist_details_page)

    def playlist_play_clicked(self, event):
        playlist = self.playlistdetails.playlist
        playlist_name = playlist.playlist_name
        logging.debug(f"Clicked playlist {playlist_name}")
        track_ids = self.playlistdetails.get_track_ids()

        self._queue.remove_all()

        if len(track_ids)==0:
            logging.debug("empty playlist")
            return

        for track in track_ids:
            queue_item = self._client.get_track_from_id(track)
            self._queue.append(queue_item)

        self.controls.set_queue_pos(0)
        first_song = self._queue[0]
        first_song.set_now_playing(True)
        self._client.get_song_async(first_song.song_id, first_song.title, self.song_file_returned)
        self.controls.start_loading()

    def playlist_append_clicked(self, event):
        playlist = self.playlistdetails.playlist
        playlist_name = playlist.playlist_name
        logging.debug(f"Clicked playlist {playlist_name}")
        track_ids = self.playlistdetails.get_track_ids()

        if len(self._queue) == 0:
            self.playlist_play_clicked(event)
            return

        if len(track_ids)==0:
            logging.debug("empty playlist")
            return

        for track in track_ids:
            queue_item = self._client.get_track_from_id(track)
            self._queue.append(queue_item)

    def playlist_append_next_clicked(self, event):
        playlist = self.playlistdetails.playlist
        playlist_name = playlist.playlist_name
        logging.debug(f"Clicked playlist {playlist_name}")
        track_ids = self.playlistdetails.get_track_ids()

        if len(self._queue) == 0:
            self.playlist_play_clicked(event)
            return

        if len(track_ids)==0:
            logging.debug("empty playlist")
            return

        for track in reversed(track_ids):
            queue_item = self._client.get_track_from_id(track)
            self._queue.insert(self.controls.queue_pos+1, queue_item)

    def update_playlists(self, event, foo, bar):
        pass


    ################
    # Shared usage #
    ################

    def current_song(self):
        queue_pos = self.controls.queue_pos
        if len(self._queue)==0:
            logging.warning("Queue not initialized yet")
            return None
        return self._queue[queue_pos]

    def play_song(self, song_file, song_title):
        """Called from many places, even outside this class.
        song_file must already be downloaded so we can load it with mediafile.
        Then it needs to update any controls that need to know of current media etc
        Also has a hack to update the queue to force a redraw"""
        # I can't seem to reuse the same object, so make another
        # and then connect the damn signals again
        if self._media:
            self._media.stop()
        self._media = AudioPlayer.new_for_filename(song_file)
        self._media.play()
        # Playing music, don't suspend
        self.application.prevent_suspend()
        self.controls.connections(self._client, self._media, self._queue, self)
        # Get QueueItem from queue to get full details
        self.controls.set_now_playing(self.current_song())
        self.mpris.new_song()

        # Also get other views with a song row to update
        for view in [
                self.playlistdetails,
                self.album_tab_details_content,
                self.album_details_content
            ]:
            self.update_now_playing_in_song_rows(view)
        self.update_now_playing_in_queue()

    def update_now_playing_in_queue(self):
        current_song = self.current_song()
        for song in self._queue:
            if song.song_id == current_song.song_id:
                song.set_now_playing(True)
            else:
                song.set_now_playing(False)
            song.notify("now_playing")


    def update_now_playing_in_song_rows(self, header_object):
        current_song = self.current_song()
        for song in header_object._track_elements:
            if song.song_id == current_song.song_id:
                song.set_now_playing(True)
                song.notify("now_playing")
            else:
                song.set_now_playing(False)
                song.notify("now_playing")
        header_object.queue_draw()

    def song_file_returned(self, source_object, result, user_data):
        self.controls.finished_loading()
        if result.had_error():
            logging.error("Had an error, stop")
            self.controls.network_issue_icon.set_visible(True)
            self.controls.network_issue_icon.set_tooltip_text(self._client.last_error)
            return
        song_file = result.propagate_value().value
        self.play_song(song_file, self._client.song_title_last_callback)

    def reorder_queue(self, from_index, to_index):
        # Dragging should drop below the drop target song
        logging.debug(f"Moving from {from_index} to {to_index} where {self.controls.queue_pos} is currently being played")

        if from_index == to_index:
            # No change
            return
        if from_index < to_index:
            # Removing the from index will decrement this
            to_index -= 1

        item = self._queue.get_item(from_index)
        self._queue.remove(from_index)

        if to_index+1 == self._queue.get_n_items():
            # We cannot insert, we want it to go at the end
            self._queue.append(item)
        else:
            self._queue.insert(to_index+1, item)

        # Also if the we move the currently played song, move the queue position
        if from_index == self.controls.queue_pos:
            self.controls.set_queue_pos(to_index+1)
        # Also if we move a song from before the currently played song to after it
        elif from_index < self.controls.queue_pos and to_index >= self.controls.queue_pos-1:
            self.controls.set_queue_pos(self.controls.queue_pos-1)
        # Also if we move a song from after the currently played song to before it
        elif from_index > self.controls.queue_pos and to_index < self.controls.queue_pos:
            self.controls.set_queue_pos(self.controls.queue_pos+1)
        # Store updated indexes on songRow
        logging.debug(f"Now queue pos is {self.controls.queue_pos}")
        self.queue_page.queue_reorder()

    def remove_queue_item(self, index):
        old_len = len(self._queue)
        new_len = old_len - 1
        item = self._queue.get_item(index)
        item_was_playing = item.is_now_playing()
        current_queue_pos = self.controls.queue_pos
        logging.info(f"Removing queue item {index} from queue of length {old_len}, with current queue position of {current_queue_pos}")
        if current_queue_pos > index:
            logging.debug(f"Decreasing queue position from {current_queue_pos} to {current_queue_pos-1}")
            self.controls.increment_queue_pos(-1)

        if item_was_playing:
            self.controls.remove_current_item_and_play_next()
            # Store updated indexes on songRow
            self.queue_page.queue_reorder()
            return

        self._queue.remove(index)
        # Store updated indexes on songRow
        self.queue_page.queue_reorder()



    @Gtk.Template.Callback()
    def _do_login(self, widget):
        dialog = NextcloudLoginDialog(0, self.settings, self._client)
        dialog.present(self)

    @Gtk.Template.Callback()
    def _do_retry(self, widget):
        self.welcome_restart_spinner()
        self._client.collection_async(self.update_collection)
        playlist_callback = self.update_playlists
        self._client.playlist_async(playlist_callback)

    def _do_refresh(self, action, parameter):
        if not self._client or not self.__logged_in:
            return
        # DE (2026-11-14): Block repeated menu and shortcut activation while refreshing.
        self.refresh_action.set_enabled(False)
        self._client.collection_async(self.update_collection)
        self._client.playlist_async(self.update_playlists)

    def _do_logout(self):
        # FIXME can we clear password remotely?
        # Clear login
        self._settings.set_string("server", "")
        self._client.set_token("")
        self._settings.set_string("user", "")
        # Quit
        self.get_application().quit()

    def is_logged_in(self):
        return self.__logged_in
