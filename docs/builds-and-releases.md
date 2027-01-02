# Builds, versions and releases

Every build of FS-UAE Launcher knows its version, who made it and from which
commit, and logs this in the build header at the top of its log file.

## Reading a version

`VERSION.FS` holds the version being worked towards: the next release, not
the last one. Every other version is made from it (`build/version.py`):

| Version | What it is |
| --- | --- |
| `3.3.0` | A release: the commit tagged `v3.3.0`. |
| `3.3.0-dev.20261126T1656+gb96cb28950` | A development build on the way to 3.3.0, made from the commit alone: its committer date and time in UTC (to the minute), and its hash. Every build of a commit that is not a release gets it, whoever makes it and wherever, also from a shallow clone. |

The versions follow [Semantic Versioning](https://semver.org/):
`3.2.35` < `3.3.0-dev.20261126T1656` < `3.3.0-dev.20261127T0905` <
`3.3.0`, and everything after `+` is ignored when comparing. Debian and RPM
packages made from the source tarball use `~` for `-`.

`python3 build/version.py` prints the version of the checkout (`--commit`
the commit, `--base` the `VERSION.FS` version).

## Kinds of builds

| Build | Version | File name | Origin | Where to get it |
| --- | --- | --- | --- | --- |
| Releases | `3.3.0` | `FS-UAE-Launcher_3.3.0_<os>_<arch>.<ext>` | `Official build (FrodeSolheim/fs-uae-launcher, GitHub Actions run <run ID>)` | GitHub Releases, with `SHA256SUMS` |
| The `dev` pre-release (the latest push to `main`) | `3.3.0-dev.<date>T<time>+g<hash>` | `FS-UAE-Launcher_dev_<os>_<arch>.<ext>`; the version is in the title, the notes and the first line of `SHA256SUMS` | as above | [The `dev` pre-release](https://github.com/FrodeSolheim/fs-uae-launcher/releases/tag/dev) |
| Workflow artifacts (pushes, tags, manual runs) | the development version, or the release version for a tag | `FS-UAE-Launcher_<version>_<os>_<arch>.<ext>` | as above | The run's page under Actions |
| Workflow artifacts of pull requests | the development version of the pull request's commit | as above | `Unofficial build (FrodeSolheim/fs-uae-launcher, GitHub Actions run <run ID>, pull request <n>)` | The pull request's checks |
| Workflow artifacts in forks | as above | as above | `Unofficial build (<owner>/<repository>, GitHub Actions run <run ID>)` | The fork's runs |
| Local builds (`python -m build all`) | as above | as above | `Unofficial build`, unless `FSUAE_LAUNCHER_BUILD_ORIGIN` is set | Made by whoever runs them |
| Running from a git checkout (`./fs-uae-launcher`) | the development version, made from git at startup | - | `Unofficial build` | - |
| The source tarball (`make dist-xz`) and what is built from it | the version when the tarball was made | `fs-uae-launcher-<version>.tar.xz` | `Unofficial build` (packagers may change `launcher/build_info.py`) | Releases have one |

`<os>_<arch>` is `Linux_x86-64`, `Linux_ARM64`, `Windows_x86-64`,
`macOS_x86-64` or `macOS_ARM64`; the extension is `.tar.xz` for Linux, `.zip`
for Windows and `.dmg` for macOS.

## The Linux and Windows downloads

The Linux `.tar.xz` and the Windows `.zip` have one folder,
`FS-UAE-Launcher`, with:

- `Launcher` (Linux) or `Launcher.exe` (Windows): a small proxy that starts
  the real executable in `Libs/<triplet>` and stands in for it, so it is what
  to run. The Linux proxy (`build/linux/proxy.c`) replaces itself with the
  real executable (`execv`); it is a static, non-PIE program, so it needs no
  particular glibc and file managers run it (a shell script would open in a
  text editor). The Windows proxy (`build/windows/proxy.c`, built with
  MinGW-w64) starts `fs-uae-launcher.exe` with the same command line and
  standard handles, waits for it and returns its exit code.
- `Libs/<triplet>/`: `fs-uae-launcher(.exe)`, with everything PyInstaller
  bundles with it in `_internal/`. The triplet is `x86_64-linux-gnu` or
  `aarch64-linux-gnu`, as for FS-UAE, or `x86_64-pc-windows-msvc`: FS-UAE's
  Windows builds use `x86_64-w64-mingw32`, but the Python bundled here is
  built with MSVC.
- `Launcher.txt`: the readme (`build/Launcher.txt`), named after the
  program, as FS-UAE 3's is `FS-UAE.txt`.
- `Locale/` and `Resources/`.

`fs-uae-launcher(.exe)` is two levels down, as in `<os>/<arch>/` before, so
it still finds `Locale` and `Resources` in `../..`.

FS-UAE 3 is unpacked into the same folder. The launcher looks for `fs-uae`
and `fs-uae-device-helper` (`fsgs/plugins/pluginexecutablefinder.py`) only
in its own installation (and in development mode first in the sibling
project folders): on Linux in its own folder, where FS-UAE 3's
Linux download puts them (`Libs/<triplet>`, the same triplet), and so also
next to it in `/usr/bin` in a system install; on Windows in
`Libs/x86_64-w64-mingw32`; on macOS in `FS-UAE 3.app` next to the
launcher's app, else in `FS-UAE.app` (FS-UAE 3's app before 3.3.0; FS-UAE
5's is also `FS-UAE.app`). In each place it looks for `fs-uae-3` before `fs-uae` (and
`fs-uae-device-helper-3` before `fs-uae-device-helper`), the names of an
FS-UAE 3 that can be installed next to FS-UAE 5. FS-UAE 3 is not a plugin:
the launcher does not look for it in the plugin folders (`plugins_dir`,
`System`, `Plugins`, `Data/Plugins`) or in `FS-UAE/<os>/<arch>` next to the
`FS-UAE-Launcher` folder, as earlier versions did. The other emulators
(DOSBox, MAME, ...) are still plugins.

FS-UAE 5 is optional, and looked for in the same installation
(`find_fs_uae_5`). When both versions are found, a drop-down next to the
Start button chooses which one to start (FS-UAE 3 by default, the
`launcher_fs_uae_version` setting); FS-UAE 5 alone is not used.
`fs-uae-device-helper` is always FS-UAE 3's.

| Where | FS-UAE 3 | FS-UAE 5 |
| --- | --- | --- |
| Development mode, looked in first | `../fs-uae-3/`, then `../fs-uae/` | `../fs-uae/od-fs/` |
| Linux download | `Libs/<triplet>/fs-uae-3` | `FS-UAE`, at the top |
| Linux packages | `/usr/bin/fs-uae-3` | `/usr/bin/fs-uae-5` |
| Windows | `Libs/x86_64-w64-mingw32/fs-uae-3.exe` | `Libs/x86_64-w64-mingw32/FS-UAE.exe` |
| macOS, next to the launcher's app | `FS-UAE 3.app` | `FS-UAE.app` |

FS-UAE 3's older name `fs-uae` is still found after `fs-uae-3`. It differs
from FS-UAE 5's `FS-UAE` only in case, so the finder compares the case of the
name also on Windows and macOS, where the file system does not.

The libraries stay in `_internal` so that FS-UAE 3 in the same Linux folder,
which finds libraries in its own folder first (rpath `$ORIGIN`), does not use
the launcher's, which can be other versions than the ones FS-UAE 3 bundles
or expects from the system. For the same reason the
launcher undoes, at startup, what PyInstaller's bootloader does to
`LD_LIBRARY_PATH` (it puts `_internal` first, and `LD_LIBRARY_PATH` is
searched before rpath), so that the programs it starts inherit the user's
environment (`fsboot.restore_library_path`).

PyInstaller bundles every library the launcher and its Qt plugins need, from
the build machine, except glibc and GL. The build then removes the ones that
must come from the user's system (`build/linux_libs.py`): `EXCLUDED`, the
same list as FS-UAE's dists' in `od-fs/build/dist/linux_libs.py` (glibc, the
C++ and GCC runtimes, GL and EGL, X11, xcb, xkbcommon, Wayland, the sound
servers', D-Bus, udev and DRM), and `EXCLUDED_FOR_GTK` (GTK 3, and glib,
fontconfig, freetype and the other libraries Qt shares with it). Last, it
removes the libraries that nothing left in the build needs (by `DT_NEEDED`,
except Python's library and extension modules, which are loaded by name):
the ones only the removed libraries needed, which depend on the build
machine. The system loads its own copies of some of them anyway,
through the libraries PyInstaller leaves out (GL drivers, and libraries the
build machine did not have, such as `libxkbcommon-x11`), and two copies of a
library, or a pair such as `libxkbcommon` and `libxkbcommon-x11` in different
versions, must not meet in one process: with a bundled `libxkbcommon` from
Ubuntu 22.04, the launcher crashed on the first key press on systems with a
newer `libxkbcommon-x11`. Private copies in Python wheels, renamed with a
hash by auditwheel (`pillow.libs/libxcb-cbbede0a.so.1.1.0`), stay.

Qt's gtk3 platform theme (`libqgtk3.so`), which Qt uses on GNOME and the
other GTK desktops for GTK's file dialogs, font and colours, is bundled, but
GTK 3 is not: the plugin uses the system's. A system GTK needs the system's
glib and fontconfig (it does not load with older ones), so those come from
the system too, as they do for PyQt6 installed with pip. Without GTK 3 on
the system, the plugin does not load, and Qt uses its gnome theme instead
(Qt's own file dialog).

The Linux x86-64 and ARM64 downloads of the same version can be unpacked
into one folder, except that each has its own `Launcher`; rename one (for
example to `Launcher (ARM64)`) to keep both.

## The build header

The launcher logs the build header first, so that it is at the top of the
log file (`FS-UAE-Launcher.log.txt` in `Cache/Logs` in the FS-UAE base
directory) and of stdout:

```text
FS-UAE Launcher version 3.3.0-dev.20261126T1656+gb96cb28950
  Origin: Official build (FrodeSolheim/fs-uae-launcher, GitHub Actions run 1234567890)
  Commit: b96cb28950cdba8504238a36a19d6a53af824f18
  Build date: 2026-11-26 17:10:07 UTC
  Build environment: Ubuntu 22.04.5 LTS; GitHub Actions runner image ubuntu22 20261109.1.0
  Running with: Python 3.14.8, Qt 6.9.2 (PyQt6 6.9.1) (frozen), on Linux-6.8.0-1017-azure-x86_64-with-glibc2.35
```

The build writes the version and identity to `launcher/build_info.py` (not
in the repository) just before PyInstaller bundles the app, and removes it
afterwards, so that a checkout that runs from source makes its version from
git. The identity comes from the environment variables
`FSUAE_LAUNCHER_BUILD_ORIGIN` (default `Unofficial build`),
`FSUAE_LAUNCHER_BUILD_ENVIRONMENT` (default: the operating system and the
GitHub runner image) and `SOURCE_DATE_EPOCH` (the build date; default now).

The origin is self-declared: anyone can make a build that says "Official
build". What proves where a download comes from is the macOS signature
(Developer ID, notarized) and the `SHA256SUMS` on the release page.

## The dist workflow

`.github/workflows/dist.yml` builds every platform and the source tarball for
pushes, pull requests, tags and manual runs.

- **macOS signing** (`FSUAE_MACOS_SIGNING`, see `macos_signing()` in
  `build/__main__.py`): `required` for `v*` tags, and for pushes to `main`
  and manual runs on `main` of `FrodeSolheim/fs-uae-launcher` (these fail
  without the signing secrets); `auto` for `main` in forks (signed when the
  secrets are there, otherwise unsigned with a warning); `off` for pull
  requests and other branches (signed ad hoc). The signing works as for
  FS-UAE's macOS dists, with the same secrets and environment variables:
  `MACOS_CERTIFICATE_P12` (the Developer ID Application certificate with its
  key, a `.p12` file in base64) and `MACOS_CERTIFICATE_PASSWORD`, which
  `build/macos-signing-keychain` puts in a temporary keychain
  (`FSUAE_MACOS_KEYCHAIN`), and `NOTARYTOOL_APPLE_ID`,
  `NOTARYTOOL_PASSWORD` and `NOTARYTOOL_TEAM_ID` for notarization. The
  identity is `Developer ID Application: Frode Solheim (<team ID>)`. On a
  Mac with the certificate in the login keychain, `python -m build all`
  signs when the `NOTARYTOOL_*` variables are set.
- **The `dev` pre-release**: for every push to `main` of
  `FrodeSolheim/fs-uae-launcher`, when every build has passed, the
  `dev-release` job replaces the files of the `dev` pre-release
  (`build/release_files.py --dev`, `build/dev_release.py`) and moves the
  `dev` tag to the commit. It is never marked as the latest release. A run
  whose builds fail leaves the previous build there, and a build of an
  earlier push that finishes later does not replace a newer one. Since the
  tag moves, `git fetch --tags` in a clone with an older `dev` tag needs
  `--force`. It also has the source tarball and the OBS files (below), and
  then has the OBS package `home:FrodeSolheim:dev/fs-uae-launcher` fetch
  them.

## OBS packages

The Debian and RPM packages on the openSUSE Build Service are built from the
source tarball of a GitHub release (or of the `dev` pre-release), which OBS
fetches itself: no OBS credentials are kept on GitHub, and the packages are
built from the published tarball, byte for byte.

Each GitHub release, and the `dev` pre-release, has the source tarball and
three small files that `build/obs/obs-files.sh` makes from it (the `obs` job
of the dist workflow):

- `fs-uae-launcher.spec`, the tarball's spec, whose `Source0` is the URL of
  the tarball in the same release (`make dist` writes the release's tag,
  `v<version>` or `dev`).
- `fs-uae-launcher.dsc`, for OBS's debtransform, which makes the Debian
  source package when OBS builds: `DEBTRANSFORM-TAR` names the source
  tarball and `DEBTRANSFORM-FILES-TAR` the `debian` folder.
- `debian.tar.xz`, the tarball's `debian` folder. The name matters: OBS
  runs debtransform only when a source file's name starts with `debian.`.

The OBS package has a `_service` file whose source services fetch the three
files (`download_url`) and then the tarball that the spec names
(`download_files`). OBS keeps what they fetched in the package, and builds and
rebuilds from it. For `home:FrodeSolheim:dev`:

```xml
<services>
  <service name="download_url">
    <param name="url">https://github.com/FrodeSolheim/fs-uae-launcher/releases/download/dev/fs-uae-launcher.spec</param>
  </service>
  <service name="download_url">
    <param name="url">https://github.com/FrodeSolheim/fs-uae-launcher/releases/download/dev/fs-uae-launcher.dsc</param>
  </service>
  <service name="download_url">
    <param name="url">https://github.com/FrodeSolheim/fs-uae-launcher/releases/download/dev/debian.tar.xz</param>
  </service>
  <service name="download_files"/>
</services>
```

The `dev-release` job runs the services after replacing the files of the
`dev` pre-release, with a token that can only do that, in the secret
`OBS_SERVICE_TOKEN_DEV` (without it, the job warns and leaves the OBS
package as it is). To set it up, once, in a checkout of the OBS package
(`osc checkout home:FrodeSolheim:dev/fs-uae-launcher`):

```sh
# The _service above, in place of the package's other files.
osc rm $(ls | grep -v '^_service$')
osc add _service
osc commit -m "Sources from the dev pre-release on GitHub"
osc token --create --operation runservice home:FrodeSolheim:dev fs-uae-launcher
```

and put the token's string in the repository's secret `OBS_SERVICE_TOKEN_DEV`
(Settings, Secrets and variables, Actions). `osc token --trigger <string>`
runs the services by hand.

## Python and the dependencies

Every platform is bundled the same way: `uv python install` installs the
Python that `.python-version` names (3.14), `uv sync` installs the locked
dependencies (`uv.lock`), and PyInstaller bundles both. The Python is a
python-build-standalone build that uv downloads, the same kind on Linux,
macOS and Windows (where MSYS2 only provides make, dos2unix, tar, zip and
the compiler for the proxy);
nothing builds Python. Each uv version knows a fixed set of these builds, so
the uv version pinned in the workflow (`setup-uv`) decides the exact Python
release and the OpenSSL it comes with: raise it from time to time to get
their fixes.

The newest Qt is not always wanted: Qt (`PyQt6-Qt6`) sets the oldest macOS
and Linux the builds run on. Qt 6.9 needs macOS 12 and glibc 2.28 (x86-64),
6.10 and 6.11 macOS 13 and glibc 2.34, and 6.12 macOS 14.4, so
`pyproject.toml` keeps PyQt6 at 6.9 for now.

## Making a release

1. Check that `VERSION.FS` has the version to release, that its section of
   `CHANGELOG.md` is complete, with the release date in its heading instead
   of "(unreleased)" (`## 3.3.0 - 2026-12-10`), and that the dist workflow
   passed for the commit. From 3.3.0 on, the section's items are under the
   headings of [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) that
   the version needs: `### Added`, `### Changed`, `### Deprecated`,
   `### Removed`, `### Fixed` and `### Security`, in that order.
2. Tag the commit and push the tag:

   ```sh
   git tag -a v3.3.0 -m "FS-UAE Launcher 3.3.0"
   git push origin v3.3.0
   ```

3. The dist workflow builds the tag. A tag that is not `v<version>` for
   `VERSION.FS` fails the builds. When every build and the source tarball
   are done, the `release` job makes a **draft** GitHub Release of the tag
   with the archives, the source tarball, the OBS files (see OBS packages)
   and `SHA256SUMS` (`build/release_files.py`, `build/draft-release`). Its title is
   `FS-UAE Launcher 3.3.0`, and its notes link to the version's section of
   `CHANGELOG.md` (to the whole file if it has no `## 3.3.0` heading).
   Nothing is published automatically; running the workflow again for the
   tag replaces the draft's files.
4. Check the draft: download the files, run `sha256sum -c SHA256SUMS`, start
   them and check the build header (`FS-UAE Launcher version 3.3.0`,
   `Origin: Official build ...`).
5. Edit the title and notes, and publish the release.
6. Bump the version for the next cycle, in one commit: `VERSION.FS` to the
   next version, a new `## <next> (unreleased)` section at the top of
   `CHANGELOG.md`, and the version in `pyproject.toml`, `uv.lock` (the
   `fs-uae-launcher-3` package), the first line of `debian/changelog` and
   `fsbuild_version` in `fs-uae-launcher.spec`. (`setup.py` reads
   `VERSION.FS`, and `make dist` sets the Debian and RPM versions of the
   source tarball itself.)

To fix a failed tag build before the release is published, delete the draft
(if any) and the tag, fix the problem on `main`, and tag again. After the
release is published, its tag is never moved.
