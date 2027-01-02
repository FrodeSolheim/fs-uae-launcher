"""What a session changes on drives that are unpacked for it, kept for the next one.

A game that is unpacked (a WHDLoad archive, for example) runs on a drive in a temporary folder,
which is deleted afterwards. The files the session has made or changed there are copied to a folder
of the game's own (saved_dir of `DriveChanges`), and put back before the next session:

- `restore` puts the saved files in the newly unpacked folder, and notes what it has then.
- `keep`, when the session has ended, saves what is not as it was noted.
- `recover` does what `keep` does for a session that ended without it (a crash), from the start
  file, where `restore` has written what it noted.

FS-UAE does this for a WHDLoad game's drive, and FS-UAE Launcher for its whole temporary folder,
with the drives as folders in it (DH0 and so on). The saved folder is laid out the same: each file
under the name it has on the host, with its `.uaem` file, and for a file the game has deleted, a
file with DELETED_MARKER in it. So files can be copied between the two programs, and the layout must
stay as it is.

Names are compared in any case, as on the Amiga.
"""

import contextlib
import hashlib
import json
import logging
import os
import shutil
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)

# In place of a file the game has deleted.
DELETED_MARKER = b"FILE_IS_DELETED"

START_FILE_VERSION = 1


@dataclass
class _Contents:
    """A folder's files (with the SHA-1 of each, or "") and folders, by casefolded relative path,
    with the path as it is on the host."""

    files: dict[str, tuple[str, str]] = field(default_factory=dict)
    folders: dict[str, str] = field(default_factory=dict)


@dataclass
class Recovery:
    """What `recover` has done: the files saved (or deleted) in saved_dir; those left as they were
    there, since they have changed since the session started; and those that could not be saved."""

    saved_dir: str
    recovered: list[str] = field(default_factory=list)
    newer: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


class DriveChanges:
    """What is saved of one drive, or of a folder with drives, in saved_dir (which need not exist).
    Files at the top whose names end in one of ignored_suffixes (lowercase) are neither restored
    nor kept: others have theirs in saved_dir too, such as the emulator's saved states.
    start_file, if given, is a file beside the drive's folder for `recover`."""

    def __init__(
        self, saved_dir: str, ignored_suffixes: tuple[str, ...] = (), start_file: str = ""
    ) -> None:
        self.saved_dir = saved_dir
        self._ignored_suffixes = ignored_suffixes
        self._start_file = start_file
        self._drive_dir = ""
        # As unpacked, without checksums; and as the session starts.
        self._unpacked = _Contents()
        self._started: _Contents | None = None
        # When recovering: what saved_dir had as the session started, the folders beside saved_dir
        # for replaced files and for those not put in place, and what is done.
        self._saved = _Contents()
        self._replaced_dir = ""
        self._newer_dir = ""
        self._recovery: Recovery | None = None

    def restore(self, drive_dir: str) -> None:
        """Puts the saved files on the drive in drive_dir, just unpacked, and notes what the drive
        has. Raises OSError when a file cannot be read or written: the session would start without
        what was saved."""
        self._drive_dir = drive_dir
        self._unpacked = self._contents(drive_dir, checksums=False)
        saved = self._contents(self.saved_dir, checksums=False)
        for path in saved.folders.values():
            target = _find(drive_dir, path)
            if os.path.isdir(target):
                continue
            if os.path.lexists(target) or not os.path.isdir(os.path.dirname(target)):
                logger.warning("Saved folder %s not restored: a file is in the way", path)
                continue
            os.mkdir(target)
        for path, _ in saved.files.values():
            source = os.path.join(self.saved_dir, path)
            target = _find(drive_dir, path)
            if os.path.isdir(target) or not os.path.isdir(os.path.dirname(target)):
                logger.warning("Saved file %s not restored: something else is in its place", path)
            elif _is_deleted_marker(source):
                if os.path.lexists(target):
                    os.remove(target)
                logger.info("Deleted file removed: %s", path)
            else:
                _copy(source, target)
                logger.info("Saved file restored: %s", path)
        self._started = self._contents(drive_dir)
        if self._start_file:
            self._write_start_file()

    def _write_start_file(self) -> None:
        # Without it the session can still be played, and what it changes kept.
        start = {
            "version": START_FILE_VERSION,
            "saved_dir": os.path.abspath(self.saved_dir),
            "drive": os.path.relpath(self._drive_dir, os.path.dirname(self._start_file)),
            "ignored_suffixes": self._ignored_suffixes,
            "unpacked": asdict(self._unpacked),
            "started": asdict(self._started or _Contents()),
            "saved": asdict(self._contents(self.saved_dir)),
        }
        try:
            with (
                _replacing(self._start_file) as temporary,
                open(temporary, "w", encoding="ascii") as file,
            ):
                json.dump(start, file)
        except OSError as e:
            logger.warning("Cannot write %s: %s", self._start_file, e)

    def keep(self) -> list[str]:
        """Saves what the session has changed on the drive since restore (nothing without one).
        Returns the files that could not be saved, each logged."""
        if self._started is None:
            return []
        started, ended = self._started, self._contents(self._drive_dir)
        failed: list[str] = []
        for key in sorted(ended.folders.keys() - started.folders.keys()):
            self._try(failed, ended.folders[key], self._make_folder)
        for key, (path, checksum) in ended.files.items():
            if started.files.get(key, ("", ""))[1] != checksum:
                self._try(failed, path, self._save_file)
        for key, (path, _) in started.files.items():
            if key not in ended.files:
                self._try(failed, path, self._save_deletion)
        # The deepest first.
        for key in sorted(started.folders.keys() - ended.folders.keys(), reverse=True):
            if key not in self._unpacked.folders:
                with contextlib.suppress(OSError):
                    os.rmdir(_find(self.saved_dir, started.folders[key]))
        if self._start_file and not failed:
            # There is nothing to recover if the program ends before the drive is deleted.
            with contextlib.suppress(OSError):
                os.remove(self._start_file)
        return failed

    def _try(self, failed: list[str], path: str, save: Callable[[str], None]) -> None:
        try:
            save(path)
        except OSError as e:
            logger.error("Cannot save %s in %s: %s", path, self.saved_dir, e)
            failed.append(path)

    def _make_folder(self, path: str) -> None:
        os.makedirs(_find(self.saved_dir, path), exist_ok=True)

    def _save_file(self, path: str) -> None:
        target = _find(self.saved_dir, path)
        source = os.path.join(self._drive_dir, path)
        if self._recovery and not self._may_replace(self._recovery, path, target, source):
            return
        os.makedirs(os.path.dirname(target), exist_ok=True)
        _copy(source, target)
        logger.info("Changed file saved: %s", target)

    def _save_deletion(self, path: str) -> None:
        target = _find(self.saved_dir, path)
        if self._recovery and not self._may_replace(self._recovery, path, target, ""):
            return
        if _key(path) in self._unpacked.files:
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with _replacing(target) as temporary, open(temporary, "wb") as file:
                file.write(DELETED_MARKER)
        elif os.path.lexists(target):
            # It was only there because it was saved.
            os.remove(target)
        logger.info("File deleted by the game: %s", target)

    def _may_replace(self, recovery: Recovery, path: str, target: str, source: str) -> bool:
        """Whether the recovered file (source, "" for a deletion) is to take target's place."""
        if source:
            new = checksum(source)
        elif _key(path) in self._unpacked.files:
            new = hashlib.sha1(DELETED_MARKER).hexdigest()
        else:
            new = ""
        place = recovered_place(
            source,
            new,
            target,
            self._saved.files.get(_key(path), ("", ""))[1],
            os.path.join(self._replaced_dir, path),
            os.path.join(self._newer_dir, path),
        )
        if place == Place.NEWER:
            recovery.newer.append(path)
        elif place == Place.FREE:
            recovery.recovered.append(path)
        return place == Place.FREE

    def _contents(self, root: str, *, checksums: bool = True) -> _Contents:
        """What is in the folder (nothing when it is not there). Raises OSError when a folder or a
        file cannot be read. Links in it are left out."""
        contents = _Contents()
        if not os.path.isdir(root):
            return contents

        def fail(error: OSError) -> None:
            raise error

        for folder, folders, files in os.walk(root, onerror=fail):
            for name in [*folders, *files]:
                path = os.path.join(folder, name)
                relative = os.path.relpath(path, root)
                if os.path.islink(path):
                    continue
                if folder == root and name in files and _key(name).endswith(self._ignored_suffixes):
                    continue
                if name in folders:
                    contents.folders[_key(relative)] = relative
                else:
                    contents.files[_key(relative)] = (
                        relative,
                        checksum(path) if checksums else "",
                    )
        return contents


def recover(start_file: str, replaced_dir: str, newer_dir: str) -> Recovery:
    """Saves what a session has changed that ended without `DriveChanges.keep`. No other program may
    be using its drive. A file may be half written, so each one that is replaced is copied first, to
    replaced_dir, and what has been saved since then is never replaced: the recovered files are put
    in newer_dir instead. Both are names of folders beside the saved one. Can be called again when
    some files failed. Raises OSError when a file cannot be read, and ValueError when the start file
    is not as `restore` wrote it."""
    with open(start_file, encoding="ascii") as file:
        start = json.load(file)
    try:
        if start["version"] != START_FILE_VERSION:
            raise ValueError(f"{start_file} is of version {start['version']}")
        saved_dir = start["saved_dir"]
        changes = DriveChanges(saved_dir, tuple(start["ignored_suffixes"]), start_file)
        changes._drive_dir = os.path.join(os.path.dirname(start_file), start["drive"])
        changes._unpacked = _Contents(**start["unpacked"])
        changes._started = _Contents(**start["started"])
        changes._saved = _Contents(**start["saved"])
    except (KeyError, TypeError) as e:
        raise ValueError(f"{start_file} is not a start file: {e!r}") from e
    if not os.path.isdir(changes._drive_dir):
        # Not a drive whose files have all been deleted.
        raise FileNotFoundError(f"{changes._drive_dir} is not there")
    changes._replaced_dir = os.path.join(os.path.dirname(saved_dir), replaced_dir)
    changes._newer_dir = os.path.join(os.path.dirname(saved_dir), newer_dir)
    changes._recovery = recovery = Recovery(saved_dir)
    recovery.failed = changes.keep()
    recovery.recovered = [path for path in recovery.recovered if path not in recovery.failed]
    return recovery


class Place(Enum):
    """Whether a recovered file can take a saved one's place."""

    FREE = "free"
    # The saved one is the same already.
    SAME = "same"
    # The saved one has changed since the session started, and stays.
    NEWER = "newer"


def recovered_place(
    source: str, new: str, target: str, saved: str, replaced: str, newer: str
) -> Place:
    """Whether a recovered file (source, with the checksum new; "" for a deletion) can take target's
    place, which had the checksum saved as the session started ("" when it was not there). If it
    can, the file there is first copied to replaced. If that is newer, source is copied to newer."""
    there = checksum(target)
    if there == new:
        # Saved before the session ended, or by an earlier attempt.
        return Place.SAME
    if there != saved:
        if source:
            _copy_to(source, newer)
        logger.warning("Not recovered, since %s is newer", target)
        return Place.NEWER
    if there:
        _copy_to(target, replaced)
    return Place.FREE


def checksum(path: str) -> str:
    """The file's SHA-1, or "" when there is none."""
    try:
        with open(path, "rb") as file:
            return hashlib.file_digest(file, "sha1").hexdigest()
    except FileNotFoundError:
        return ""


def _copy_to(source: str, target: str) -> None:
    os.makedirs(os.path.dirname(target), exist_ok=True)
    _copy(source, target)


def _key(path: str) -> str:
    return path.replace(os.sep, "/").casefold()


def _find(root: str, path: str) -> str:
    """Where the relative path is or goes in root: each name as it is spelled there, in any case."""
    current = root
    for name in path.split(os.sep):
        found = os.path.join(current, name)
        if not os.path.lexists(found) and os.path.isdir(current):
            wanted = name.casefold()
            names = (n for n in os.listdir(current) if n.casefold() == wanted)
            found = os.path.join(current, next(names, name))
        current = found
    return current


def _is_deleted_marker(path: str) -> bool:
    with open(path, "rb") as file:
        return file.read(len(DELETED_MARKER) + 1) == DELETED_MARKER


def _copy(source: str, target: str) -> None:
    """Copies the file and its date (the Amiga's, for a file without a .uaem file)."""
    with _replacing(target) as temporary:
        shutil.copyfile(source, temporary)
        status = os.stat(source)
        os.utime(temporary, ns=(status.st_atime_ns, status.st_mtime_ns))


@contextlib.contextmanager
def _replacing(target: str) -> Iterator[str]:
    """Gives a temporary file to write, which takes target's place once it is whole."""
    folder, name = os.path.split(target)
    # Not with tempfile, whose files only the user can read.
    temporary = os.path.join(folder, f".{name}.{os.getpid()}.tmp")
    try:
        yield temporary
        os.replace(temporary, target)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(temporary)
        raise
