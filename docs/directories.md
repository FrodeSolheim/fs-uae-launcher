# Directories and the data directory

FS-UAE Launcher, FS-UAE and FS-UAE 3 keep your files in the same
directories and find them the same way. `Paths.ini` in the **data
directory** says where they are.

## The data directory

| Platform | Data directory |
| --- | --- |
| Windows | `%APPDATA%\FS-UAE` (the Roaming application data folder) |
| Linux | `$XDG_DATA_HOME/FS-UAE`, by default `~/.local/share/FS-UAE` |
| macOS | `~/Library/Application Support/FS-UAE` |

The data directory is hidden by default. Choose **Open Data Directory** in
FS-UAE Launcher's main menu to open it in your file manager.

On Windows, the data directory is in your roaming application data folder.
With a roaming domain profile, Windows copies it between computers, large
floppy, hard drive and cache folders included, and OneDrive's folder backup
covers Documents but not AppData: move such directories elsewhere in
`Paths.ini`.

## Paths.ini

The first time an updated FS-UAE Launcher, FS-UAE or FS-UAE 3 starts, it
writes `Paths.ini` in the data directory:

- **On a new system,** `Paths.ini` has `base_dir = .`, and your folders are
  in the data directory itself: `ROMs`, `Configurations`, `Floppies`,
  `Hard drives`, `CD-ROMs`, `Save states`, `Plugins` and so on.
- **If you already have a base directory** from an earlier version
  (`~/FS-UAE`, `Documents/FS-UAE`, or the folder named in a `base-dir` file
  in `fs-uae-launcher` or `fs-uae` in your user configuration folder),
  `Paths.ini` points to it and to the folders you already have there, with
  their current names (`Kickstarts`, `Hard Drives`, `Data/Settings.ini`,
  ...). Nothing is moved, copied or renamed.

If your base directory is on an external drive, connect it before the first
start of an updated program. Otherwise your folders are not found, and
`Paths.ini` gets the directories of a new system: edit it, or delete it once
the drive is connected.

An example for an existing `~/FS-UAE`:

```ini
[paths]
base_dir = /home/user/FS-UAE
roms_dir = Kickstarts
hard_drives_dir = Hard Drives
save_states_dir = Save States
settings_file = Data/Settings.ini
```

You can edit `Paths.ini` to move a directory, for example
`floppies_dir = /media/external/Floppies`, or change `base_dir` to move
every directory not listed separately. `base_dir` is relative to the folder
`Paths.ini` is in, the other paths relative to `base_dir`, and `~/` is your
home directory. Delete `Paths.ini` to detect the directories again the next
time one of the programs starts.

If `Paths.ini` has an error, or a directory in it can't be created (a drive
that isn't connected, for example), FS-UAE Launcher shows the error, naming
the file or the directory, and quits. It never falls back to another place
on its own. A missing directory is created with its parents, though: one on
a mount point (such as `/media/usb`) whose drive is not mounted is created on
the system disk.

FS-UAE Launcher's own folders (`Covers`, `Titles`, `Screenshots`,
`Downloads`, `Workspace/Fonts`) are in the base directory. `WHDLoad.key`
and `WHDLoad.prefs` are read from `whdload_dir`, which is the base directory
itself if they were there when `Paths.ini` was written. Plugins (the other
emulators) are looked for in `plugins_dir` first, then in `System`, `Plugins`
and `Data/Plugins` in the base directory, and then next to FS-UAE Launcher.
FS-UAE 3 is not a plugin: it is looked for only in FS-UAE Launcher's own
installation (see `builds-and-releases.md`).

`Portable.ini [directories]` is no longer read: set the directories in
`Paths.ini` instead. Settings files from very old versions
(`Data/FS-UAE Launcher.ini`, and `launcher.settings` in `fs-uae` in your
user data folder) are no longer moved to `Settings.ini`.

When FS-UAE Launcher starts FS-UAE 3, the configuration it writes has
`kickstarts_dir`, `configurations_dir`, `controllers_dir`,
`hard_drives_dir`, `cdroms_dir`, `save_states_dir`, `themes_dir`,
`cache_dir`, `logs_dir` and `plugins_dir`, as absolute paths, so that an
older FS-UAE 3 uses the same directories. `base_dir` is in it only in
portable mode or with a chosen base directory (that folder, below); an
updated FS-UAE 3 otherwise finds the same `Paths.ini` itself.
`fs-uae-device-helper`, which lists the input devices, has no `base_dir`
option: it gets the same folder in the `FS_UAE_BASE_DIR` environment
variable, which FS-UAE Launcher otherwise removes from the environment of
both.

## Taken screenshots

Screenshots go to `screenshots_output_dir` in the settings. When it is not
set, they go to `FS-UAE` in your Pictures folder (`xdg-user-dir PICTURES`
on Linux, the Pictures folder on Windows, `~/Pictures` on macOS), created
when it is first needed. If there is no Pictures folder, or it is your home
folder itself, they go to `Pictures/FS-UAE` in your home folder.

## Portable mode and a chosen base directory

- **Portable mode:** if there is a `Portable.ini` file (with any content)
  in the folder FS-UAE Launcher is in, or a folder above it, that folder is
  the data directory, and `Paths.ini` is written there with `base_dir = .`.
  Since any `Portable.ini` counts, one that another program put in a folder
  above FS-UAE Launcher (at the top of a USB drive, say) turns portable mode
  on too: remove it, or move FS-UAE Launcher out from under it.
- **A chosen base directory:** `--base-dir=<folder>` on the command line,
  or the `FS_UAE_BASE_DIR` environment variable (deprecated; the option
  wins), makes FS-UAE Launcher use `<folder>/Paths.ini` for that run. If the
  folder has no `Paths.ini`, its directories are detected without writing
  one.

The full rules are in FS-UAE's developer documentation, "Data directory
and Paths.ini".
