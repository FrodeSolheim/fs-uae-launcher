"""Extracting Amiga archives (`.lha`, `.lzx`, `.zip`) to a folder, as FS-UAE's directory filesystem
shows a folder to the Amiga: with the files' Amiga names, protection bits, dates and comments.

`open_archive` reads an archive's members (`ArchiveMember`: its Amiga path, and `AmigaMetadata`),
whatever its format; `extract` writes all of them, or the files and folders chosen, to an
`AmigaFolder`, which stores them as the directory filesystem (`od-fs/fsdb_host.cpp` in FS-UAE)
reads them back:

- Names: an Amiga name is written as the host file name the filesystem maps it to
  (`host_file_name`), and paths are case-insensitive, as on the Amiga: a folder keeps the spelling
  it already has, and a file written again with another spelling replaces the earlier one.
- Dates: the file's modification time, as the Amiga's local time (the Amiga has no time zone).
- Protection bits and comments: a `.uaem` file beside the file or folder (`<name>.uaem`), only
  when they are not what the filesystem assumes without one (`----rwed`, no comment), or for
  every file and folder with `always_uaem`. A `.uaem` file left from an earlier extraction that
  is no longer needed is removed.
"""

import datetime
import os
import re
import stat
import zipfile
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol

from lhafile import LhaFile

from .lzx import LzxError, LzxFile, LzxInfo

# The protection bits the directory filesystem gives a file without a `.uaem` file.
DEFAULT_PROTECTION = "----rwed"
PROTECTION_FLAGS = "hsparwed"
UAEM_SUFFIX = ".uaem"

# Characters FS-UAE's directory filesystem percent-escapes in host file names (`evilchars` in
# od-fs/fsdb_host.cpp), in addition to control characters.
HOST_UNSAFE_CHARS = '%\\*?"/|<>'

_LHA_METHOD = re.compile(rb"-(lh[0-9a-z]|lz[s45]|pm[0-2])-")


class ArchiveError(ValueError):
    """The file is not an archive that can be read, or a member of it is damaged."""


class ExtractionCancelled(Exception):
    """The extraction was cancelled (extract's cancelled returned True)."""


@dataclass(frozen=True)
class AmigaMetadata:
    """A file's or folder's protection bits as AmigaDOS lists them ("hsparwed", "-" for a bit not
    set), date (the Amiga's local time; None if unknown) and comment."""

    protection: str = DEFAULT_PROTECTION
    date: datetime.datetime | None = None
    comment: str = ""

    @property
    def needs_uaem(self) -> bool:
        """Whether the directory filesystem needs a `.uaem` file to see the protection bits and the
        comment (the date is the host file's modification time)."""
        return self.protection != DEFAULT_PROTECTION or self.comment != ""


@dataclass(frozen=True)
class ArchiveMember:
    """A file or folder in an archive: its Amiga path ("/" between the names, no leading or
    trailing "/"), and its size (0 for a folder)."""

    path: str
    is_dir: bool
    size: int
    metadata: AmigaMetadata

    @property
    def name(self) -> str:
        return self.path.rpartition("/")[2]


class Archive(Protocol):
    """An archive opened by open_archive: its members, in the archive's order, and their data."""

    path: str
    members: list[ArchiveMember]

    def read(self, member: ArchiveMember) -> bytes:
        """The member's data.

        Raises:
            ArchiveError: If the member is damaged.
        """
        ...

    def close(self) -> None: ...


def open_archive(path: str) -> Archive:
    """The archive at path: an LHA, LZX or ZIP archive, by its contents (not by its name). Members
    whose paths would leave the folder they are extracted to are left out.

    Raises:
        ArchiveError: If the file cannot be read as an archive.
    """
    try:
        with open(path, "rb") as f:
            head = f.read(22)
    except OSError as e:
        raise ArchiveError(f"Cannot read {path}: {e}") from e
    if head.startswith(b"LZX"):
        return _LzxArchive(path)
    if head.startswith(b"PK"):
        return _ZipArchive(path)
    if _LHA_METHOD.fullmatch(head[2:7]):
        return _LhaArchive(path)
    raise ArchiveError(f"{path} is not an LHA, LZX or ZIP archive")


def member_path(name: str) -> str | None:
    """The Amiga path of an archive member's name, or None if it would leave the folder it is
    extracted to (".." or nothing but separators). A backslash separates folders too, as it does
    on a Windows host."""
    parts = [part for part in name.replace("\\", "/").split("/") if part not in ("", ".")]
    if not parts or ".." in parts:
        return None
    return "/".join(parts)


def host_file_name(amiga_name: str) -> str:
    """The host file name for an Amiga file name, as FS-UAE's directory filesystem stores it.

    A port of `aname_to_nname` in od-fs/fsdb_host.cpp (which FS-UAE Launcher's
    `amiga_filename_to_host_filename` was converted from), so that the emulated Amiga sees the
    original name: characters that are not safe on the host (control characters and
    HOST_UNSAFE_CHARS, including `%` itself), a trailing dot or space, the third character of a
    reserved DOS device name (`AUX`, `CON`, `PRN`, `NUL`, `LPT<digit>` and `COM<digit>`, alone or
    followed by a dot and anything), and the last character of a name ending in `.uaem` (any
    case) are written as `%xx` (lowercase hex). The escaping is the same on every host OS, as in
    the core. The name is ISO-8859-1 text; Python writes it to the host as Unicode (UTF-8 on
    Linux), as the core does.
    """
    length = len(amiga_name)
    escape = set()
    upper = amiga_name[:3].upper()
    device_length = 0
    if upper in ("AUX", "CON", "PRN", "NUL"):
        device_length = 3
    elif upper in ("LPT", "COM") and length > 3 and "0" <= amiga_name[3] <= "9":
        device_length = 4
    if device_length and (length == device_length or amiga_name[device_length] == "."):
        escape.add(2)
    if amiga_name.endswith((".", " ")):
        escape.add(length - 1)
    if amiga_name.lower().endswith(UAEM_SUFFIX):
        escape.add(length - 1)
    return "".join(
        f"%{ord(c):02x}" if i in escape or ord(c) < 32 or c in HOST_UNSAFE_CHARS else c
        for i, c in enumerate(amiga_name)
    )


def uaem_text(metadata: AmigaMetadata, date: datetime.datetime) -> str:
    """A `.uaem` file's text, in the format od-fs/fsdb_host.cpp reads: `<protection bits> <date>
    <comment>` and a newline, the date with hundredths of a second. Every character of the comment
    is percent-escaped, as FS-UAE Launcher did (`encode_file_comment`), but always with two hex
    digits: the core decodes `%` followed by exactly two hex digits."""
    encoded = "".join(f"%{byte:02x}" for byte in metadata.comment.encode("ISO-8859-1", "replace"))
    stamp = date.strftime("%Y-%m-%d %H:%M:%S") + f".{date.microsecond // 10000:02d}"
    return f"{metadata.protection} {stamp} {encoded}\n"


class AmigaFolder:
    """A folder on the host (made if missing) that files are written to as FS-UAE's directory
    filesystem sees them (see the module's description). Amiga paths use "/" and are relative to
    the folder. With always_uaem, every file and folder written gets a `.uaem` file. A `.uaem` file
    has the date of its file or folder; for one without a date, default_date, else the host
    file's modification time."""

    def __init__(
        self,
        root: str,
        *,
        always_uaem: bool = False,
        default_date: datetime.datetime | None = None,
    ) -> None:
        self.root = root
        self.always_uaem = always_uaem
        self.default_date = default_date
        os.makedirs(root, exist_ok=True)
        # Lowercased Amiga folder path => Amiga folder path as it is on the host.
        self._dirs: dict[str, str] = {"": ""}
        # Host folder => its entries' lowercased names => the names.
        self._listings: dict[str, dict[str, str]] = {}
        # Host folders and the dates to give them once everything is written in them.
        self._dir_dates: dict[str, datetime.datetime] = {}

    def amiga_dir(self, path: str) -> str:
        """The folder's path with the spelling it has on the host, if it is there."""
        key = path.lower()
        if key in self._dirs:
            return self._dirs[key]
        parent, _, name = path.rpartition("/")
        parent = self.amiga_dir(parent)
        existing = self._existing(self._host_path(parent), name)
        spelled = existing if existing is not None else name
        return f"{parent}/{spelled}" if parent else spelled

    def amiga_path(self, path: str) -> str:
        """The path with its folders' spelling on the host."""
        parent, _, name = path.rpartition("/")
        parent = self.amiga_dir(parent)
        return f"{parent}/{name}" if parent else name

    def make_dir(self, path: str, metadata: AmigaMetadata | None = None) -> str:
        """Makes the folder and its parents, or finds it with any spelling; returns its path as it
        is on the host. With metadata, the folder gets its date (once everything is written in
        it, finish) and, where needed, a `.uaem` file."""
        key = path.lower()
        created = self._dirs.get(key)
        if created is None:
            parent, _, name = path.rpartition("/")
            parent = self.make_dir(parent) if parent else ""
            host_parent = self._host_path(parent)
            existing = self._existing(host_parent, name)
            if existing is not None and not os.path.isdir(self._host_path_in(parent, existing)):
                raise ArchiveError(f"{path}: a file is in the way of the folder")
            spelled = existing if existing is not None else name
            created = f"{parent}/{spelled}" if parent else spelled
            if existing is None:
                os.makedirs(self._host_path(created), exist_ok=True)
                self._listing(host_parent)[host_file_name(name).lower()] = host_file_name(name)
            self._dirs[key] = created
        if metadata is not None:
            host_path = self._host_path(created)
            self._write_uaem(host_path, metadata)
            if metadata.date is not None:
                self._dir_dates[host_path] = metadata.date
        return created

    def write_file(self, path: str, data: bytes, metadata: AmigaMetadata | None = None) -> str:
        """Writes the file (with its date and, where needed, a `.uaem` file); returns its path as
        it is on the host. A file there with another spelling is replaced."""
        parent, _, name = path.rpartition("/")
        parent = self.make_dir(parent) if parent else ""
        host_parent = self._host_path(parent)
        existing = self._existing(host_parent, name)
        if existing is not None:
            existing_path = self._host_path_in(parent, existing)
            if os.path.isdir(existing_path):
                raise ArchiveError(f"{path}: a folder is in the way of the file")
            if existing != name:
                os.remove(existing_path)
                _remove_if_there(existing_path + UAEM_SUFFIX)
        written = f"{parent}/{name}" if parent else name
        host_path = self._host_path(written)
        with open(host_path, "wb") as f:
            f.write(data)
        self._listing(host_parent)[host_file_name(name).lower()] = host_file_name(name)
        metadata = metadata or AmigaMetadata()
        self._write_uaem(host_path, metadata)
        if metadata.date is not None:
            _set_date(host_path, metadata.date)
        return written

    def finish(self) -> None:
        """Gives the folders written their dates, the deepest first (writing in a folder changes
        its date)."""
        for host_path in sorted(self._dir_dates, key=lambda p: p.count(os.sep), reverse=True):
            _set_date(host_path, self._dir_dates[host_path])
        self._dir_dates.clear()

    def _write_uaem(self, host_path: str, metadata: AmigaMetadata) -> None:
        uaem_path = host_path + UAEM_SUFFIX
        if not (self.always_uaem or metadata.needs_uaem):
            _remove_if_there(uaem_path)
            return
        date = (
            metadata.date
            or self.default_date
            or datetime.datetime.fromtimestamp(os.stat(host_path).st_mtime)
        )
        with open(uaem_path, "w", encoding="ascii", newline="\n") as f:
            f.write(uaem_text(metadata, date))

    def _existing(self, host_parent: str, amiga_name: str) -> str | None:
        """The Amiga name of the entry in the host folder with the name in any case, if any."""
        host_name = self._listing(host_parent).get(host_file_name(amiga_name).lower())
        return None if host_name is None else amiga_file_name(host_name)

    def _listing(self, host_dir: str) -> dict[str, str]:
        listing = self._listings.get(host_dir)
        if listing is None:
            try:
                names = os.listdir(host_dir)
            except OSError:
                names = []
            listing = self._listings[host_dir] = {name.lower(): name for name in names}
        return listing

    def _host_path(self, amiga_path: str) -> str:
        if not amiga_path:
            return self.root
        return os.path.join(self.root, *(host_file_name(part) for part in amiga_path.split("/")))

    def _host_path_in(self, amiga_parent: str, amiga_name: str) -> str:
        return os.path.join(self._host_path(amiga_parent), host_file_name(amiga_name))


def extract(
    archive: Archive,
    folder: AmigaFolder,
    paths: Iterable[str] | None = None,
    *,
    progress: Callable[[int, int], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> list[str]:
    """Writes the archive's members to the folder: all of them, or the files and folders paths
    names (Amiga paths in the archive, any case), each with what is in it, at the folder's top
    (a folder "Game/Data" chosen is written as "Data", with its contents). Folders the archive
    has no member for are made as needed. progress is called with the number of members written
    and the number to write, cancelled before each member. Returns the paths written, as they are
    in the folder.

    Raises:
        ArchiveError: If a member is damaged, or a file and a folder are in each other's way.
        ExtractionCancelled: If cancelled returned True (what was written stays).
    """
    chosen = _chosen(archive.members, paths)
    written = []
    try:
        for index, (member, path) in enumerate(chosen):
            if cancelled is not None and cancelled():
                raise ExtractionCancelled()
            if member.is_dir:
                written.append(folder.make_dir(path, member.metadata))
            else:
                written.append(folder.write_file(path, archive.read(member), member.metadata))
            if progress is not None:
                progress(index + 1, len(chosen))
    finally:
        folder.finish()
    return written


def _chosen(
    members: Sequence[ArchiveMember], paths: Iterable[str] | None
) -> list[tuple[ArchiveMember, str]]:
    """The members to write and the paths to write them to (see extract)."""
    if paths is None:
        return [(member, member.path) for member in members]
    chosen = []
    seen = set()
    for path in paths:
        prefix = member_path(path)
        if prefix is None:
            continue
        lower = prefix.lower()
        cut = len(prefix) - len(prefix.rpartition("/")[2])
        for member in members:
            member_lower = member.path.lower()
            if member_lower == lower or member_lower.startswith(lower + "/"):
                if member_lower not in seen:
                    seen.add(member_lower)
                    chosen.append((member, member.path[cut:]))
    return chosen


# --------------------------------------------------------------------------------------------------
# The formats


class _LhaArchive:
    def __init__(self, path: str) -> None:
        self.path = path
        try:
            self._lha = LhaFile(path)
        except Exception as e:
            raise ArchiveError(f"{path} cannot be read as an LHA archive ({e})") from e
        self._names: dict[str, str] = {}
        self.members: list[ArchiveMember] = []
        for info in self._lha.infolist():
            path_in_archive = member_path(info.filename)
            if path_in_archive is None:
                continue
            is_dir = info.is_dir()
            protection = info.amiga_protection or DEFAULT_PROTECTION
            metadata = AmigaMetadata(protection, info.date_time, lha_comment(info.comment))
            size = 0 if is_dir else info.file_size
            self.members.append(ArchiveMember(path_in_archive, is_dir, size, metadata))
            self._names[path_in_archive] = info.filename

    def read(self, member: ArchiveMember) -> bytes:
        try:
            data: bytes = self._lha.read(self._names[member.path])
        except Exception as e:
            raise ArchiveError(f"{member.path} in {self.path} is damaged ({_describe(e)})") from e
        return data

    def close(self) -> None:
        fp = getattr(self._lha, "fp", None)
        if fp is not None:
            fp.close()


def lha_comment(comment: str | bytes | None) -> str:
    """An LHA member's Amiga file comment as a string. lhafile gives the comment Amiga LhA stores
    after the file name (level 0 and 1 headers) as a string, and the one from a comment extended
    header (level 1 and 2) as bytes."""
    if comment is None:
        return ""
    if isinstance(comment, bytes):
        return comment.decode("ISO-8859-1")
    return comment


class _LzxArchive:
    def __init__(self, path: str) -> None:
        self.path = path
        try:
            self._lzx = LzxFile(path)
        except (LzxError, OSError) as e:
            raise ArchiveError(f"{path} cannot be read as an LZX archive ({e})") from e
        self._infos: dict[str, LzxInfo] = {}
        self.members: list[ArchiveMember] = []
        for info in self._lzx.infolist():
            path_in_archive = member_path(info.filename)
            if path_in_archive is None:
                continue
            metadata = AmigaMetadata(
                _lzx_protection(info.protection), _lzx_date(info), info.comment
            )
            self.members.append(ArchiveMember(path_in_archive, False, info.file_size, metadata))
            self._infos[path_in_archive] = info

    def read(self, member: ArchiveMember) -> bytes:
        try:
            return self._lzx.read(self._infos[member.path])
        except Exception as e:
            raise ArchiveError(f"{member.path} in {self.path} is damaged ({_describe(e)})") from e

    def close(self) -> None:
        pass


# LZX's protection field: the bit that allows (or sets) each of AmigaDOS's flags (fsgameutil.lzx).
_LZX_PROTECTION_BITS = {"h": 32, "s": 64, "p": 128, "a": 16, "r": 1, "w": 2, "e": 8, "d": 4}


def _lzx_protection(value: int) -> str:
    return "".join(flag if value & _LZX_PROTECTION_BITS[flag] else "-" for flag in PROTECTION_FLAGS)


def _lzx_date(info: LzxInfo) -> datetime.datetime | None:
    """The member's date. The year field means different years in archives from different packers
    (od-fs/Docs/Development/LZX format.md): read as the WHDLoad archives use it."""
    date = info.date
    field = date.year_field
    # REVIEW: 31 is 2001 in some archives and 2007 in others; 2007 is taken.
    if field <= 30:
        year = 1970 + field
    elif field <= 50:
        year = 1976 + field
    elif field >= 60:
        year = 1942 + field
    else:
        year = 1970 + field
    try:
        return datetime.datetime(year, date.month, date.day, date.hour, date.minute, date.second)
    except ValueError:
        return None


class _ZipArchive:
    def __init__(self, path: str) -> None:
        self.path = path
        try:
            self._zip = zipfile.ZipFile(path)
        except (zipfile.BadZipFile, OSError) as e:
            raise ArchiveError(f"{path} cannot be read as a ZIP archive ({e})") from e
        self._infos: dict[str, zipfile.ZipInfo] = {}
        self.members: list[ArchiveMember] = []
        for info in self._zip.infolist():
            path_in_archive = member_path(info.filename)
            if path_in_archive is None:
                continue
            is_dir = info.is_dir()
            try:
                date: datetime.datetime | None = datetime.datetime(*info.date_time)
            except ValueError:
                date = None
            comment = info.comment.decode("ISO-8859-1")
            metadata = AmigaMetadata(_zip_protection(info), date, comment)
            size = 0 if is_dir else info.file_size
            self.members.append(ArchiveMember(path_in_archive, is_dir, size, metadata))
            self._infos[path_in_archive] = info

    def read(self, member: ArchiveMember) -> bytes:
        try:
            return self._zip.read(self._infos[member.path])
        except Exception as e:
            raise ArchiveError(f"{member.path} in {self.path} is damaged ({_describe(e)})") from e

    def close(self) -> None:
        self._zip.close()


# ZIP's "version made by" system of an archive made on an Amiga, and of one made on UNIX.
_ZIP_AMIGA = 1
_ZIP_UNIX = 3


def _zip_protection(info: zipfile.ZipInfo) -> str:
    """The member's protection bits: an Amiga's from the high 16 bits of the external attributes
    (as Info-ZIP on the Amiga stores them: r, w, e and d set when allowed); for a UNIX archive,
    w and d only when the owner may write; otherwise the default."""
    attributes = info.external_attr >> 16
    if info.create_system == _ZIP_AMIGA:
        # REVIEW: Not checked against an archive made on an Amiga. Info-ZIP stores AmigaDOS's
        # protection bits with r, w, e and d flipped (AmigaDOS sets them when denied).
        return "".join(
            flag if attributes & (0x80 >> i) else "-" for i, flag in enumerate(PROTECTION_FLAGS)
        )
    if info.create_system == _ZIP_UNIX and attributes and not attributes & stat.S_IWUSR:
        return "----r-e-"
    return DEFAULT_PROTECTION


# --------------------------------------------------------------------------------------------------
# Host files


def amiga_file_name(host_name: str) -> str:
    """The Amiga name of a host file name: its %xx escapes decoded (host_file_name's reverse)."""
    return re.sub(r"%([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), host_name)


def find_host_path(root: str, path: str) -> str | None:
    """The host path of the file or folder at the Amiga path (relative to the host folder root, "/"
    between the names, a leading ":" or "/" ignored) as the directory filesystem finds it: each
    name in any case (AmigaDOS compares names so), through the host names it maps them to. None if
    it is not there."""
    current = root
    for part in path.lstrip(":/").split("/"):
        if not part:
            continue
        try:
            names = os.listdir(current)
        except OSError:
            return None
        wanted = part.casefold()
        match = next((n for n in names if amiga_file_name(n).casefold() == wanted), None)
        if match is None:
            return None
        current = os.path.join(current, match)
    return current


def amiga_path(host_path: str, root: str, volume: str) -> str | None:
    """The Amiga path of a file or folder in a folder mounted as a volume (root, as volume:), as
    the directory filesystem shows it ("Shared:WHDLoad/Games"; "Shared:" for root itself), or None
    if it is not in root. Links are followed on both sides (root may be a link to a folder)."""
    real_root = os.path.realpath(root)
    real_path = os.path.realpath(host_path)
    try:
        relative = os.path.relpath(real_path, real_root)
    except ValueError:
        # On another drive (Windows).
        return None
    if relative == os.curdir:
        return f"{volume}:"
    parts = relative.split(os.sep)
    if parts[0] == os.pardir:
        return None
    return f"{volume}:" + "/".join(amiga_file_name(part) for part in parts)


def _describe(error: Exception) -> str:
    return str(error) or repr(error)


def _set_date(host_path: str, date: datetime.datetime) -> None:
    """Gives the file the date as its modification time: the Amiga's local time, as the host's
    local time, as the directory filesystem reads it back."""
    try:
        timestamp = date.timestamp()
        os.utime(host_path, (timestamp, timestamp))
    except (OSError, OverflowError, ValueError):
        pass


def _remove_if_there(path: str) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
