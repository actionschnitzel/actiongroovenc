#  ActionGrooveNC

<p align="center">
  <img src="data/icons/hicolor/scalable/apps/actiongroove_NC.png"
       alt="Screenshot of ActionGrooveNC"
       title="Screenshot of ActionGrooveNC"
       width="30%">
</p>

This project is a fork of [NextGroove](https://gitlab.gnome.org/dean36963/nextgroove). Since the original project is no longer maintained, ActionGrooveNC aims to continue its development, improve the existing codebase, and introduce further enhancements.

ActionGrooveNC is maintained and developed as a separate fork by Timo
Westphal. NextGroove was created by Dean Birch; its original copyright and
GPL-3.0-or-later licensing notices remain in the applicable source files.

## Changes in 0.6.7

- @DE: Show the current file, transferred size and a progress bar during uploads.
- @DE: Add Daniel Eckstein to the German translator credits.


![a](screenshots/screenshot_1.png "Screenshot of ActionGrooveNC")


## Current Capabilities

 - Connects to a Nextcloud instance of your choice.
 - Can select music from an album view (most recent first), filtering by an artist first, or playlists.
 - Allows adding albums/playlists/songs to the queue, either at the end or after the current song.
 - Basic MPRIS support allowing to be controlled via common controls and shortcuts.
 - Drag&Drop to Queue 
 - Caches album art, and can optionally cache songs.
 - Can save current play queue as a playlist.
 - Uploads selected files or folders to the configured Nextcloud Music folder without overwriting existing files.
 - Scans new and modified music files after an upload.
 - Refreshes the collection from the main menu or with Ctrl+R.
 - Adaptive and works at mobile resolution.
 - Does *not* support other media like podcasts.

## Uploading music

1. Log in to Nextcloud and select **Upload** from the main menu or press Ctrl+U.
2. Choose individual local files or a local folder, then select **Start upload**.
3. Follow the current file and overall upload progress in the dialog, then check
   the upload and scan results. After the scan, select **Refresh** from the
   main menu or press Ctrl+R to update the collection. <!-- @DE -->

Uploads preserve the selected folder and its subfolders, including non-audio
files such as cover art. Symbolic links are not uploaded. Before every upload,
the app retrieves the configured folder from Nextcloud Music and displays the
destination. If the configured path is `/`, files are uploaded to the root of
the user's Nextcloud files. If the settings or folder cannot be accessed, the
upload is stopped. Existing files are skipped, not overwritten.

After at least one successful upload, the app checks the entire Nextcloud Music
collection for new and modified music files and scans those that need it.
Scan failures are reported separately from upload failures.

When running from the source tree with `run-dev.py`, `msgfmt` from the gettext
package is required to compile the translations.

For English screenshots with a gradient in place of album artwork, start the
development version with:

```bash
ACTIONGROOVENC_NO_ALBUM_ART=1 LANGUAGE=en LC_ALL=C.UTF-8 python3 run-dev.py
```

This only affects that run; starting the app normally restores album artwork
and uses the system language.

## Portable release archive

Releases include an architecture-independent `actiongroovenc-VERSION-linux-any.tar.gz`
for packaging services such as FlatPark. It bundles Requests and its Python
dependencies, but needs Python 3, PyGObject, GTK 4, libadwaita, libsecret and
GStreamer from the host or runtime. Extract it and run `actiongroovenc/actiongroovenc`.
It is tested with Python 3.14 in the GNOME Platform 51 runtime, which provides
these system dependencies.

To build the archive, install Meson, Ninja, gettext, GLib development tools,
desktop-file-utils and pip, then run:

```bash
python3 packaging/build-portable.py dist/portable
```

The Python dependencies are downloaded as hash-verified, architecture-independent
wheels.

## Contributing and Issues

Haven't defined a contributing guide yet at such an early stage.
Pushing the project out there to see if anyone finds this useful.

Raising issues is welcome, but I don't devote much time to this project.

A lot of the current code needs a heavy refactor into something much tidier
and using preferred patterns of signal based connections.
