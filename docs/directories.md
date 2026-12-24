# Directories

FS-UAE Launcher keeps your files in its **data folder** (called the base
directory before 3.3.0), as FS-UAE 3 does. It does not share FS-UAE 5's
default data folder or read its `Paths.ini`, but you can choose the same
folder in both. The `Data` folder inside it is not the data folder: it holds
the databases and the game images. The names in options and files keep the
old word: `--base-dir`, `FS_UAE_BASE_DIR` and the `base-dir` file.

## The data folder

FS-UAE Launcher uses the first of these:

1. `--base-dir=<folder>` on the command line (relative to the current
   folder).
2. **Portable mode:** the folder with a `Portable.ini` file (with any
   content), if there is one in the folder FS-UAE Launcher is in or a folder
   above it. Since any `Portable.ini` counts, one that another program put
   in a folder above FS-UAE Launcher (at the top of a USB drive, say) turns
   portable mode on too: remove it, or move FS-UAE Launcher out from under
   it.
3. The `FS_UAE_BASE_DIR` environment variable.
4. The folder named in a `base-dir` file in `fs-uae-launcher`, then `fs-uae`,
   in your user configuration folder (`~/.config` on Linux,
   `~/Library/Preferences` on macOS, `%APPDATA%` on Windows, where the
   `fs-uae` folder is spelled `FS-UAE` when FS-UAE Launcher creates it: it
   is the same folder as FS-UAE 5's default data folder). `~/` and `$HOME/`
   at the start mean your home folder. Looking for the files creates no
   folders.
5. `~/FS-UAE`, if it exists.
6. `FS-UAE` in your Documents folder, created if needed.

The Folders page in the settings dialog shows the folder in use. **Change…**
writes another folder to the `base-dir` file in `fs-uae` (which FS-UAE 3
reads too, so that it uses the same folder when started on its own), and
**Use default** removes that file; either removes the one in
`fs-uae-launcher`, which would come first. The choice is used from the next
start, and nothing is moved. The page cannot change the folder when 1, 2 or
3 above chose it (`fsboot.base_dir_source`, `save_base_dir`).

## The folders in it

| Folder | What is in it |
| --- | --- |
| `Kickstarts` | Kickstart ROMs, and other ROMs |
| `Configurations` | Configurations |
| `Floppies`, `Hard Drives`, `CD-ROMs` | Disk images |
| `Save States` | Save states |
| `Controllers` | Controller configurations |
| `Themes` | Themes |
| `Cache` | The cache, and log files in `Cache/Logs` |
| `Data` | The databases and the game images (and `Settings.ini` before 3.3.0) |
| `System` | Plugins (also looked for in `Plugins` and `Data/Plugins`) |

FS-UAE Launcher's own folders (`Covers`, `Titles`, `Screenshots`,
`Downloads`) are in the data folder too, and so are `WHDLoad.key` and
`WHDLoad.prefs`.

The settings file is `Settings.ini` in the data folder, found as FS-UAE 5
finds it: `Settings.ini` at the top if it exists, otherwise
`Data/Settings.ini` (where it was before 3.3.0) if that exists, otherwise a
new `Settings.ini` at the top. An existing file is not moved, so FS-UAE
Launcher and FS-UAE 5 share one file in a folder they both use
(`find_settings_path` in `fsbc/settings.py`). FS-UAE 3 is not a plugin: it is looked for only in FS-UAE
Launcher's own installation (see `builds-and-releases.md`).

A `[directories]` section in a `Portable.ini` in the data folder can
move folders, relative to the data folder, for example
`kickstarts_dir = Amiga/Kickstarts`.

The log files are `FS-UAE-Launcher.log.txt` and, for FS-UAE Arcade,
`FS-UAE-Arcade.log.txt`, in `Cache/Logs`.

## ROMs

Kickstarts and other ROMs are looked for in `Kickstarts`, then in `ROMs` in
the data folder when it exists (where FS-UAE 5 imports ROMs, when it uses
the same data folder). FS-UAE Launcher never creates `ROMs`; ROMs it
imports go to `Kickstarts`.

## FS-UAE 3

When FS-UAE Launcher starts FS-UAE 3, the configuration it writes has
`base_dir`, and `kickstarts_dir`, `configurations_dir`, `controllers_dir`,
`hard_drives_dir`, `cdroms_dir`, `save_states_dir` and `themes_dir`, so that
FS-UAE 3 uses the same folders.

## Taken screenshots

Screenshots go to `screenshots_output_dir` in the settings. When it is not
set, they go to `FS-UAE` in your Pictures folder (`xdg-user-dir PICTURES`
on Linux, the Pictures folder on Windows, `~/Pictures` on macOS), created
when it is first needed. If there is no Pictures folder, or it is your home
folder itself, they go to `Pictures/FS-UAE` in your home folder.

With `screenshots_output_game_dirs = 1` in the settings, each game started by
FS-UAE Launcher or FS-UAE Arcade gets its own folder there, named after the
game. A folder left empty is removed when the game ends.

## OpenRetro mode

With `--openretro`, the data folder is `OPENRETRO_BASE_DIR`, or
`~/OpenRetro`, with its own folders (`Media/ROMs`, `Media/Floppies`,
`Data/Configs`, ...). `ROMs` in it is not searched.
