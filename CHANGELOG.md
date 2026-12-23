# Changelog

The changes in each version of FS-UAE Launcher, newest first. From 3.3.0 on, the format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## 3.3.0 (unreleased)

### Added

- Development builds get versions such as 3.3.0-dev.20261126T1656+gb96cb28950 (the commit's date, time and hash), and releases are built from `v*` tags.
- The build header at the top of the log file names the version, the origin of the build (official or unofficial), the commit and the build date.
- The latest development build is available from the "dev" pre-release on GitHub.
- Launcher.txt, a readme, in the Linux and Windows downloads.
- Kickstarts and other ROMs are also found in ROMs in the data folder, when it exists, where FS-UAE 5 imports ROMs.
- The Folders page in the settings chooses the data folder (the base directory before 3.3.0) from the next start, as FS-UAE 5 does: Change… and Use default. The choice is saved in the base-dir file that FS-UAE 3 reads too (~/.config/fs-uae/base-dir on Linux, ~/Library/Preferences/fs-uae/base-dir on macOS, %APPDATA%\FS-UAE\base-dir on Windows), so FS-UAE 3 started on its own uses the same folder. It cannot be changed there when --base-dir, FS_UAE_BASE_DIR or Portable.ini chose the folder.
- WHDLoad games can run with any WHDLoad version released on whdload.de, also one newer than the launcher. WHDLoad, the Kickstart relocation tables, the XPK libraries and OSEmu.400 come from their original archives (the WHDLoad release archive, skick346.lha, xpk_User.lha and jst.lha), looked for in Resources/WHDLoad in the data folder and in plugins, and downloaded there when missing, from files.fs-uae.net or else from whdload.de or Aminet. In offline mode, put them there yourself.
- Every WHDLoad game gets the XPK libraries and OSEmu.400.
- The WHDLoad settings page chooses the WHDLoad version for every game that does not choose one itself.
- A controller that no config file matches is mapped from SDL's mapping for it (SDL's own, or SDL_GameControllerDB's, which FS-UAE 3 bundles), which FS-UAE 3's device helper passes on, translated to the universal gamepad as FS-UAE 3 does: FS-UAE Arcade's menu works with it, and the joystick configuration starts from it when there is no bundled config for the controller. Needs FS-UAE 3.3.
- FS-UAE Arcade can be used with a mouse: a click on the card in the middle opens it and one on another card brings it to the middle, the wheel scrolls, a game's menu follows the pointer, a click on the controllers' page starts the game, and the right or back button goes back. The "+" in the top bar now opens its menu when it is clicked.
- Favorites in FS-UAE Arcade, without changing the openretro.org list: "Add to Favorites" under "Play Game" in a game's menu, or Space (or the west button of a gamepad, X on an Xbox controller) on the selected game, adds it to Favorites, or removes it, and a star follows the name of a favorite. The Favorites list merges the openretro.org Favorites list with the games added or removed here, kept in Favorites.txt in the Data folder; it is a card of its own in FS-UAE Arcade's "+" menu, which offers List only when there are other lists, and the only Favorites entry of the game list selector in FS-UAE Launcher. The List filter and the lists have card images, and FS-UAE Arcade's notifications fit their text.
- Genre, Year and Players filters in FS-UAE Arcade's "+" menu, next to Platform and Letter: Genre offers the main openretro.org genre tags (Adventure, Platform, Puzzle, Shooter, Sports, etc.), Year the years of the games (a game without a known year is in none), and Players 1 player, 2, 3 or 4 players, and 2 or 4 players at once; each offers only the choices that have games among those shown, and is left out when there are none.
- FS-UAE Arcade's game screen shows the game's genre, developer, publisher, number of players and description left of its cover, and the bottom bar shows its genres after the platform. Left moves to a description longer than the panel, Up and Down scroll it a page at a time, Right goes back to the menu; the wheel scrolls it under the mouse pointer.
- FS-UAE Arcade translates the game's description into the launcher's language with MyMemory (mymemory.translated.net) when "Arcade translates game descriptions with MyMemory" is on in the Arcade settings (arcade_translate_descriptions, off by default): 5,000 characters a day for nothing, 50,000 with an e-mail address (arcade_translation_email). While a description is being translated, a turning ring of dots and "Translating the description…" stand in its place, so that it is not taken for a game without description. Translations are kept in Cache/Translations, and a description that cannot be translated stays in English.

### Changed

- The OBS packages are built from the source tarball of the GitHub release, which OBS fetches with its source services, with fs-uae-launcher.spec, fs-uae-launcher.dsc and debian.tar.xz next to it in the release. The dev pre-release has them too, and the OBS packages in home:FrodeSolheim:dev are updated from it on every push to main.
- The Linux packages depend on fs-uae-3 3.3 (FS-UAE 3.3, the OBS package that installs FS-UAE 3 as fs-uae-3) instead of fs-uae, which will later be FS-UAE 5.
- The base directory is called the data folder, as in FS-UAE 5, in the user interface and the documentation. The names in options and files stay: base_dir, --base-dir, FS_UAE_BASE_DIR and the base-dir file. The Data folder in it is not the data folder.
- The downloads bundle Python 3.14 (was 3.12), with OpenSSL 3.5.
- The Linux download uses the system's GTK 3 (for GTK's file dialogs, font and colours on GNOME and other GTK desktops) instead of bundling one, and the system's glib, fontconfig and freetype with it.
- WHDLoad games run with WHDLoad 19.2 (was 18.5) unless their configuration chooses another version.
- lhafile 0.4.1 (was 0.3.1): names in .lha archives have / between directories on Windows too. The Linux packages need python3-lhafile 0.4.1 or newer, and Python 3.10 or newer.
- Every HTTP request (openretro.org, downloads, update check, net play, FS-UAE Arcade's images) sends the user agent FS-UAE-Launcher/<version> (<operating system>; <architecture>), such as FS-UAE-Launcher/3.3.0 (Linux; x86-64), the same form as FS-UAE 5's (was python-requests/<version>).
- The Linux and Windows downloads are laid out like FS-UAE 5's: start Launcher (Linux) or Launcher.exe (Windows) at the top of the folder. The program and its libraries are in `Libs/<triplet>`: `Libs/x86_64-linux-gnu`, `Libs/aarch64-linux-gnu` or `Libs/x86_64-pc-windows-msvc` (was `<os>/<arch>`, for example Windows/x86-64), with PyInstaller's libraries in `_internal`. As FS-UAE 5's, the archives have no top folder.
- FS-UAE is no longer a plugin: the launcher finds FS-UAE 3 only in its own installation. Unpack the FS-UAE 3 download of the same version into the launcher's folder (Linux and Windows; it is then in the launcher's `Libs/<triplet>` on Linux, `Libs/x86_64-w64-mingw32` on Windows), or put FS-UAE 3.app (FS-UAE.app before 3.3.0, also still found) next to the launcher's app (macOS); a system install finds it next to the launcher in /usr/bin. fs-uae-3 is found before fs-uae. FS-UAE 3 in the Plugins or System folder, or in an FS-UAE folder next to the launcher's, is not found any more.
- Looking for the base-dir file no longer creates the fs-uae and fs-uae-launcher folders in the user configuration folder at every start; on Windows, the fs-uae one (in %APPDATA%, the same folder as FS-UAE 5's default data folder) is spelled FS-UAE when the launcher creates it.
- The log files are FS-UAE-Launcher.log.txt and FS-UAE-Arcade.log.txt (was fs-uae-launcher.log.txt and fs-uae-arcade.log.txt), named as FS-UAE's.
- Taken screenshots go to FS-UAE in the Pictures folder by default (was Screenshots in the Documents folder), as FS-UAE's.
- Settings.ini is saved by merging the changed settings into the file on disk, keeping what other programs wrote there, and is not written over when it cannot be read.
- Settings.ini is found as FS-UAE 5 finds it: Settings.ini at the top of the data folder if it exists, otherwise Data/Settings.ini if that exists, otherwise a new Settings.ini at the top (was always Data/Settings.ini). An existing file is not moved, so FS-UAE Launcher and FS-UAE 5 share their settings in a folder they both use.
- Updated the bundled Python packages (PyInstaller 6.22, Pillow 13, PyObjC 13.1 and others). PyQt6 stays at 6.9, so that macOS 12 and glibc 2.28 are still supported.
- The macOS app icon is in the current macOS style.
- Updated Italian translation.
- The configuration keys x_whdload_args and x_whdload_version are whdload_args and whdload_version, as in FS-UAE 5. Configurations and Settings.ini with the old names are still read, and saved with the new ones; a launcher before 3.3.0 does not start the WHDLoad game of a configuration saved by 3.3.0, and uses its own WHDLoad version for it.
- FS-UAE Arcade's filter and list cards (All, Platform, Letter, Shuffle, List, each letter and each list) show the covers of the games they lead to, four of them, or one when there are fewer, under their title instead of a placeholder letter, and the bottom bar shows these games' screenshots instead of empty frames. Platform cards keep their picture and show their games' screenshots. The Platform filter is offered when the games shown are for several platforms, the List filter when there are lists, and the Letter filter lists the letters that have games. A menu with a single card no longer scrolls.
- In FS-UAE Arcade, a game without a cover shows its title picture on its card, or its name when it has no picture at all, and the title picture and the cover take the place of missing screenshots in the bottom bar.

### Fixed

- A game that deleted a file from its hard drive (an unpacked hard drive, such as a .zip) no longer ends with a TypeError after FS-UAE quits, which left the temporary folder behind, and the file stays deleted the next time instead of coming back empty.
- Each joystick is no longer listed a second time, with its name in quotes, among the devices for the joystick ports: the device helper's SDLName line was taken for a device.
- The joystick configuration starts from the bundled config for the controller again: SDL 2.26 and newer put a checksum of the controller's name in its GUID, which the bundled configs, named by GUIDs from before, do not have. A GUID without its config is now also tried without the checksum, as SDL does.
- In the downloads (not the Linux packages), the built-in input configs were not found, so FS-UAE Arcade did not react to the keyboard, and the built-in gamepad configs were not used either: the paths in their list start with ./, which a resource in Resources/fsgs.zip is not found by.
- The RPM package requires PyQt6 (it required PyQt5, which the launcher no longer uses) and PyOpenGL, as the Debian package does.
- The fs-uae-arcade package, Debian and now RPM too, installs /usr/bin/fs-uae-arcade, which starts FS-UAE Arcade (fs-uae-launcher --arcade); make install installs it too. The Debian package, built from the launcher's source since 3.2.22, was empty, and replaced the older fs-uae-arcade package that had the command.
- FS-UAE Arcade's notifications have the size of the other texts: their font kept the size computed for the small window that Arcade opens before going full-screen.
- FS-UAE Arcade draws the whole frame in its window again when a text is shown for the first time: what followed the text went to framebuffer 0, which is not the window's with Qt's QOpenGLWidget.
- Fixed .7z archives, which could not be read.
- Fixed loading plugins (.py files in the System directory), which failed with Python 3.12 and newer.
- Fixed finding FS-UAE and other plugins on ARM64 (Linux and Apple silicon): the launcher looked in an "Unknown" folder instead of "ARM64".
- Fixed FS-UAE and the other programs started by the Linux download using the launcher's bundled libraries instead of their own or the system's (PyInstaller's `LD_LIBRARY_PATH` is now undone at startup).
- Fixed the Linux download crashing on the first key press, for example when typing a configuration name, on systems with a newer libxkbcommon than the build machine's. The download no longer bundles the X11, xcb, xkbcommon, Wayland and D-Bus libraries, which now come from the system, as FS-UAE's.
- Fixed the window's icon on Wayland: the application's ID now matches its desktop file.
- Fixed the launcher not exiting after the emulator quits, when a game is started directly from the command line (for example `fs-uae-launcher game.lha`, as frontends such as EmulationStation do).

## 3.2.35 - 2025-09-18

- Dark mode fix for Windows (more reliable detection of dark mode).
- Bumping version to 3.2.35 to synchronize version with FS-UAE.

## 3.2.23

- Minor workaround for macOS 12 running on too old hardware (?)

## 3.2.22

- Fix fs-uae-launcher.exe icon on Windows.
- On macOS, open FS-UAE.app via "open" and not by running the executable directly (fixes focus).
- FS-UAE executable was not found correctly in side-by-side configuration.

## 3.2.21

- Restore support for older Python versions.
- Make the launcher compatible with PyQt5 also.

## 3.2.x

- Improved fusion dark theme.
- Automatically use fusion dark theme if Windows or macOS in dark mode.
- Arcade: Fixed error with Texture getting multiple size args.
- Prefer X11 over Wayland because Qt still seems to work better with X11.
- Netplay server improvements [ztronzo].
- PyQt6 support [BluewizardNet].
- Build ARM64 versions also via GitHub.
- Package the Launcher slightly differently.
- Update build scripts to not depend on bash (better on Windows).
- Other Minor code cleanup and bug fixes, remove use of `pkg_resources`.

## 3.1.x

- Allow `FS_GAMESYS_RUN_DIR` to be relative to cwd.
- Fixes for PyQt5 errors observed on Fedora 35.
- Removed cacert.pem (should be handled by certifi package now).
- Launcher settings plugins page did not respect new FS-UAE/System directory.
- Remove empty "Directories" settings page.
- Fix disappearing configs when `base_dir` is specified with a trailing slash.
- Prefer $HOME/FS-UAE if it exists, otherwise use $DOCUMENTS/FS-UAE.
- Added lots of game controller configs.
- Support ~/ when  overriding `base_dir` in config file + create dir if needed.
- Fix layout issues caused by floats not being acceptedby pyqt5 any more.
- Fix loading WHDLoad .lha archives on Windows.
- Some changes to how/where plugins are found.
- Build system update.
- Official builds created with pyinstaller.
- Better support for High-DPI displays in Windows.

## 3.0.5

- Packaging change to satisfy Apple's changed notarization process (sigh).
- Workaround for old file database entries with incorrect \ escape.

## 3.0.4

- Filename escaping for FS-UAE and .uaem comments when using .lha files as HDs.
- Fixed bug in escaping of \ in archive.py.

## 3.0.3

- Fixed crash when starting the Launcher in a KDE environment.

## 3.0.2

- Another fix for global WHDLoad quit key.
- Fixed a misleading warning when cyberstorm ROM was not found (3.0.1).

## 3.0.1

- Scanner bug prevented Conquests of the Longbow WHDLoad to be recognized.
- The correct kickstart wasn't always loaded.
- Cloanto ROMs were not always decrypted.
- Fix for global WHDLoad quit key.

## 3.0.0

- Fixes a problem when launching WHDLoad archived games with OpenRetro database enabled and with a matching orhaned variant in the database.
- Imported updated translations from crowdin.com.

## 2.9.12dev

- Fixed recently introduced bug when downloading files via cache.

## 2.9.11dev

- Plugins can provide files for offline use (WHDLoad, JST, SKick, etc).
- Use newer version of uae-configuration, OSEmu.400.
- Added support for .xz-compressed files.
- GUI options to toggle game mode / governor warning on Linux.

## 2.9.10dev

- Support WHDLoad versions 18.4 and 18.5 (game database).
- Revert `fullscreen_mode` to default when upgrading from older versions.
- Hide the fullscreen mode button from quick settings panel.
- Fix OpenRetro.org login, rebranded oagd.net to openretro.org.
- Use requests library for all http(s) communication, fixes macOS cert issue.

## 2.9.9dev

- Support `hd_requirements` = xpkmaster.library.
- Use https:// for more fs-uae.net and openretro.org communication.
- Only preselect the favorite variant if the files are found.
- Added 8BitDo controller configurations, updated dualshock 3 for Linux.
- Index uncompressed content of .gz/.adz/.roz files.
- Ignore .lha files when lhafile extension is not present.
- Imported updated translations from crowdin.com.

## 2.9.8dev

- Support new `whdload_quit_key` option with online game database.
- Disabled (global) `whdload_quit_key` setting, see new FS-UAE option.
- Fixed problem on Windows where devices were sometimes not detected.
- Remove kickstart warnings when not using Amiga platform.
- Added elapsed time to log file (to debug startup time).
- Imported updated translations from crowdin.com.

## 2.9.7dev

- Fix detection of Windows 10.
- Support building with latest version of MSYS2.
- Include quick setting to toggle display of bezel.
- Quite a bit of changes, but many related to non-Amiga platforms.

## 2.9.6dev

- Imported updated translations from crowdin.com.
- Moved additional game databases to a separate settings page.

## 2.9.5dev

- Added support for WHDLoad 18.3.
- New quick settings panel (initial version) with toggle button.
- Tweaked Fusion Adwaita theme colors to better match recent GNOME theme.
- Controller configs for 8Bitdo SFC30 and Zero gamepads.
- Controller config for DualShock 3 in bluetooth mode on Linux.
- Make configurations list wider when window width is quite large.
- Remember last selected game list on startup.
- Lots of changes for non-Amiga/CDTV/CD32 game support.
- New GUI setting to enable use of additional game platforms.
- Disable config controls when loading a non-Amiga platform game.
- Fix check for startup-sequence when determining if an archive is WHDLoad.

## 2.9.4dev

- Try to use config from game database when launching with a WHDLoad archive.
- New startup argument --no-auto-detect-game to disable the above feature.
- Save directory based on archive name when launching with an archive.
- Fixed a bug where rating icons could disappear from variants list.
- New option `whdload_preload`, defaults to 1 (change in behavior).
- More language flags for the status bar.
- New option to toggle close buttons in dialogs. FIXME: Not in all dialogs yet.
- New reset to defaults button on settings pages. FIXME: GUI does not update yet.

## 2.9.3dev

- Fix for published/unpublished status of variants.
- Extract WHDLoad arguments from .info file when loading a WHDLoad archive.
- Set floppy drive volume (empty) to 0 when starting with a WHDLoad archive.
- Show error message when version started is too old (cannot read databases).
- New option `whdload_quit_key` to set global quit key, added to settings UI.
- Renamed "Joystick" to "Controller" in settings dialog.
- Improved look on Windows 10.
- Updated look for the settings dialog.
- Updated button links to option docs.
- Updated FS-UAE Launcher icon.
- CDTV games (from database) did not set CDTV model.

## 2.9.2dev

- Try ralphschmidt-cyberstorm-ppc-4471.rom if cyberstormppc.rom is not found.
- Also look for ralphschmidt-cyberstorm-ppc-4471.rom in Amiga Forever dir.
- Fix file name when saving controller configs on macOS.
- Fix configurations not showing up since 2.9.1dev.
- Indicate unpublished variants in variants list.
- When enabling "unpublished" entries, list unpublished variants last.
- Imported updated translations from crowdin.com.

## 2.9.1dev

- Added requests python library, start using for HTTPS support.
- Removed six python library.
- Sync "unpublished" games from the online game database, option to show.
- Added UI control for `joystick_port_0_autoswitch`.
- Can install kick33180.A500 / kick33180.A500.RTB for WHDLoad.
- Fixed save state dir when starting with UUID parameter.

## 2.9.0dev

- New option `whdload_boot_dir` must be used to enable an old feature, previously it was enabled by the presence of Hard Drives/WHDLoad.
- Removed some debug code left by accident (causing rating variants to fail).
- Make game scanner more forgiving if parent game uuid is not found.
- Fixed problem where rating could be reset for first loaded game/variant.
- New experimental option: `relative_temp_feature`.

## 2.7.15dev

- Imported updated translations from crowdin.com.

## 2.7.14dev

- Fixed recently introduced problem using joystick configuration tool.
- A3000 chip RAM was erroneously set to 1 MB.
- Added new languages to language selector: Esperanto, Dutch and Hungarian.
- Imported updated translations from crowdin.com.

## 2.7.13dev

- Show launch dialog when running configs directly from command line.
- Show launch errors (if any) in error message box when running from cmdline.
- Use `expect_version` option to verify that FS-UAE version matches.
- Launcher can be started with a zip/lha file containing disk images [jbl007].
- Launcher can be started with more than one floppy image path as command line arguments.
- Launcher can be started with more than one CD-ROM image path as command line arguments (will default to CD32 model in this case).
- Properly load last config file (if applicable) when starting.
- Unsaved config options will no longer be restored on startup (last used game or config will be fully reloaded).
- When using --config:key=value options, start with empty config (unless a specific config is loaded via the command line).
- Store maximized = 0 state properly when window is unmaximized.
- Imported updated translations from crowdin.com.

## 2.7.12dev

- Added settings for for FS-UAE Arcade.
- Minor fixes for scan/refresh dialogs.
- Fix for the xrandr refresh rate detector.
- Change variant rating buttons into a choice control.
- Fixed rating variants (broke in 2.7.10dev).
- More code cleanup.

## 2.7.11dev

- Revert to HTTP due to certificate validation not working properly.

## 2.7.10dev

- It is now possible (but highly discouraged) to put config options in advanced settings to function as global defaults. You will get a warning message on the status bar if you do this.
- If a required ROM is not find, be more specific about which one.
- Launch dialog replaced with "inline" status information.
- Disable start button while FS-UAE is running.
- Notice on status bar when custom config options are in use.
- Warning on status bar when custom `uae_*` config options are in use.
- Config controls show auto-selected value.
- GUI indicates what floppy/CD drives are currently enabled.
- Removed `uaegfx_card` control, automatically change config to `graphics_card`.
- Fixed recently introduced bug in memory override selectors.
- Stop button in game database sync dialog with repeated errors works now.
- Some minor UI adjustments to the configuration panels.
- Added GUI selectors for JIT compiler, dongle type, `save_disk`, `network_card`, `freezer_cartridge` and more.
- Moved drive count selectors to the floppy/CD tabs.
- Join IRC netplay lobby specific to the FS-UAE major/minor version.
- Use https://fs-uae.net and https://openretro.org URLs.
- Fixed a compatibility issue with Qt 5.2 (availableGeometryChanged).
- Cached images can be read from pre-generated zip files to reduce the amount of small files.
- Force the kickstarts directory to be included in file scanner.
- Game list selector entry was not respected after updating the game db.

## 2.7.9dev

- Warn about old plugin versions, if detected.
- Detect ~/.wine/users/Public/Documents/Amiga Files, if present.
- Some changes to the settings dialog, video pages merged from 3 to 2.
- Scanned files were not stored with proper relative paths on Windows.
- New GUI controls for monitor, fullscreen mode, video sync and monitor info.
- New settings control for starting FS-UAE with full keyboard emulation.
- Fixed issue when you have a mouse with the same device name as a joystick.
- More compact binary distributions, far fewer data files.
- OS X: New skeleton .app launchers for portable suite.
- Windows: Proxy executables passes on arguments.
- CD-based games are now downloadable from OAGD.net locker (if the user has them stored there).
- Recognize .ccd CD variants from the online game database.

## 2.7.8dev

- You can add custom config on startup (--config:key=value). Especially useful when auto-launching games and you want to override config.
- You can start with custom settings (--settings:key=value). Note that the changed settings will be permanent / saved.
- Make distinction between Amiga device type and host device more explicit.
- Made launch dialog non-modal.
- Net play feature is enabled by default.
- Moved net play UI into a separate window.
- Clear search field when changing game/config list in dropdown.
- All .sqlite databases moved into Data/Databases.
- Some user interface adjustments.
- Quite a bit of code cleanup and some restructuring.

## 2.7.7dev

- Always sort variant list in rated order from oagd.net, but prefer locally available variants.
- Automatically scan $BASE/AmigaForever/Amiga Files/Shared/rom for Kickstarts.
- Automatically add $BASE/AmigaForever/Amiga Files to file scanner.
- Kickstart import: Show how many ROM files were imported (or warn if none).
- Blacklist `mouse_integration` from advanced settings (use per-config instead).
- Added support for WHDLoad 18.2, set as default version.

## 2.7.6dev

- Most dialogs are non-modal again.
- Misc user interface updates.

## 2.7.5dev

- Remember maximized state.

## 2.7.4dev

- Fixed bug when base-dir in config file had a trailing slash.
- Imported updated translations from crowdin.com.

## 2.7.2dev

- Fixed /hostgame netplay command (server was started on wrong port).

## 2.5.41dev

- Support FS-UAE environment variables in advanced settings.
- Fix appearance settings when theme is set to standard.
- Imported updated translations from crowdin.com.

## 2.5.40dev

- New option `launcher_font_size`.
- Enable screenshot bar for 1280x720 resolution.
- Launcher WHDLoad zip (command line): use A1200 model.

## 2.5.39dev

- CD images for database games will now be extracted from archives on demand. (there will always be a temp copy made right now, even when not needed).
- If you give the launcher (command line) the path to a zip or lha, it will try to find a contained WHDLoad slave and configure an A600 + 8MB fast RAM and start FS-UAE.
- Updated Info.plist and specified 10.7.0 as minimum OS X version.
- Added version update check for beta branch.
- Imported updated translations from crowdin.com.

## 2.5.38dev

- Updated joystick configuration dialog.
- Save SDL 2.0 GUIDs (and more info) in the controller configurations.
- Configuration dialog: load builtin config if no user config exists.
- Imported updated translations from crowdin.com.

## 2.5.37dev

- Fixed bug in login window, added close buttons to login/logout.
- Fixed OAGD.net locker uploader (really, this time).
- Added new logging options panel to settings dialog.
- Imported updated translations from crowdin.com.

## 2.5.35dev

- Added All Games / All Configurations to drop-down.
- Nicer behavior when kickstart ROM for chosen model is missing.
- Moved more warnings and information to status bar.
- Fixed handling of downloadable games.
- Use Fusion QT style on all platforms by default.
- Default to Fusion Adwaita style variant when running under GNOME 3.
- Show warning icon in settings if option is overriden by configuration.
- Fixed OAGD.net locker uploader.
- New additional configuration page.
- Moved custom configuration (button) to additional config page.
- Removed some "noise" from custom configuration and advanced settings.

## 2.5.34dev

- Changed tab panel appearance on OS X to match other platforms.
- Renamed language prefs to appearance prefs, added launcher theme option.
- Close login dialog before opening database refresh dialog.
- Settings UI for specifying empty floppy drive volume (or disabling it).
- Added keyboard settings to configure equals/insert/backslash/less mapping.
- Added support for WHDLoad 18.1, set as default version.
- Replaced some icons, added new rom/ram icon.
- Fixed an issue with the new CPU selection.

## 2.5.33dev

- FS-UAE Launcher / Arcade defaults to require PyQt5 now.
- Minimum OS X version (for official builds) is now 10.7 due to QT 5.5.
- Updated GUI layout.
- More expansion config controls (cpu, accelerator, graphics card, ++).
- Fixed issue with `get_real_case` usage on case sensitive systems (Linux).
- Login / logout entries in main menu did not update correctly.
- Redesigned model selection GUI (more room for additional models / presets).
- More Amiga model presets added.
- Do not write empty FS-UAE config values (less noise in the logs).
- Do not write known launcher-only settings to temp FS-UAE config file.
- Do not use a temporary kickstart dir, so FS-UAE will find accelerator ROMs.
- `hard_drive_x_label` and `hard_drive_x_priority` did not show in custom config.

## 2.5.32dev

- Added settings GUI control to select full-screen monitor.

## 2.5.31dev

- Imported updated translations from crowdin.com.

## 2.5.30dev

- Fixed loading with variant UUID on command line.
- Added a basic WHDLoad settings page (tweak splash delay, show directory for WHDLoad.key file).
- Fixed loading of .fs-uae config files containg % character in values.
- Fixed on-demand download of floppy images from HTTP.
- Remove some inefficiences when selecting database games in config list.
- Fixed look of variant choice control under OS X.

## 2.5.28dev

- Fixed Windows console appearing when using portable launchers.
- Automatically maximize when desktop height <= 768.
- Support for multiple game databases.
- Remove window border when running under GNOME 3 with desktop height <= 768.

## 2.5.25dev

- Fixed problem locating translation files in some cases.
- Reverted to preferring QT4 for now.
- Added several joystick configs [johanpalmqvist].

## 2.5.24dev

- New user interface layout (config list on the left).
- Improved support for lower-resolution displays.
- Preliminary support for new config visualization (`config_feature=1`).
- Prefer QT5 when running the launcher, QT4 when running the arcade interface.
- Fixed bug preventing Windows version from joining the net play lobby.
- Also look for ../bin/fs-uae on Linux/Unix.

## 2.5.23dev

- Fixed joystick configurations, added --add-dummy-joystick arg for testing.
- Require at least Python 3.2 to start, if not, abort with error.
- Code cleanup, removed Python 2.x compatibility code.
- setup.py: reject installation to default python library dir.
- Makefile: Added separate install, install-program and install-data targets.

## 2.5.22dev

- Add support for WHDLoad 18.0.
- Make WHDLoad 18.0 the default WHDLoad version.

## 2.5.21dev

- Allow clearing preferred joystick(s) via settings UI.
- Can start with path to .fs-uae file as final argument (auto-runs configuration via FS-UAE Launcher).
- Can start with game uuid as final argument (auto-runs preferred variant).
- Can start with variant uuid as final argument (autu-runs specified variant).
- Fixed issue caused by QT normalizing (NFC) paths on OS X.

## 2.5.19dev

- Fixed launcher net play GUI (broken in dev versions since the move to QT).

## 2.5.15dev

- Added awareness of required ROMs for Picasso IV, Cyberstorm PPC.
- Added new models A4000/PPC, A4000/OS4, A4000, A500/512K.
- Added .bin extension to rom scanner (useful for Picasso IV ROM).

## 2.5.12dev

- Fixed bugs in ADF and HDF creator.

## 2.5.8dev

- Added settings GUI control for `keyboard_input_grab` option.

## 2.5.6dev

- Add .nobackup file to Documents/FS-UAE/Cache.
- Fixed a bug in adf/hdf creator.
- Include "show all database games" (`database_show_games` = 0) in settings.

## 2.5.5dev

- Added GUI control for option `database_show_adult`.
- Automatically update game list when `database_show_[games/adult]` changes.
- Fixed (python 3) bug in download hard drive via HTTP feature.

## 2.5.4dev

- Fixed startup error when base-dir config file is used.

## 2.5.3dev

- Disable strict mode when parsing .fs-uae files.

## 2.5.2dev

- Can download kickstarts for WHDLoad from OAGD.net locker.
- Python 3 compatibility fixes.
- Python 3.2 is the target minimum requirement now.
- PyQt4 is the preferred Qt Python API if found.
- Windows / OS X packages are assembled with `cx_Freeze`.
- Dialogs work better in desktop environments w/o close buttons.

## 2.5.1dev

- Case insensitive kickstart scan on startup.
- Added support for Greek language.

## 2.5.0dev

- Windows portable version didn't store relative paths.
- Properly locate A500 kickstart on first startup when it exists.
- Don't refresh the online database when running the file scanner.
- Game database changes for better forward compatibility.
- Adult filter for game database, enabled by default.
- Use search term tag:adult to show adult games.
- New option `database_show_adult` to show adult games by default.
- Can search for quoted words to require exact word match.
- Fixed some translated strings used incorrectly.
- Updated translations: pl [grimi].
- Fixed multiple file selection when using PyQt.
- Added 256 kB chip RAM to the chip memory selector.
- Updated translations: de [jbl007], es [albconde], it [Speedvicio], da [tomse], nb.
- Fixed a bug preventing `hd_requirements` = workbench from working.
- Fixed a bug which is also a syntax error with Python < v2.7.
- Fixed a potential startup problem when PATH has non-ASCII characters.
