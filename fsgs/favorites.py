"""Favorite games: the Favorites list from openretro.org merged with the games added or removed
in FS-UAE Arcade on this computer. The local changes are kept in Favorites.txt in the Data folder,
one game UUID per line: the games added locally, then, after a minus sign, the games of the
openretro.org list hidden locally. Adding and removing favorites needs neither an
account nor a connection, since the openretro.org lists cannot be changed from here."""

import os

from fsgs.FSGSDirectories import FSGSDirectories

FAVORITES_FILE_NAME = "Favorites.txt"
REMOVED_PREFIX = "-"


class Favorites:
    _instance: "Favorites | None" = None

    def __init__(self, path: str, remote_uuids: list[str]) -> None:
        self.path = path
        self.set_remote_uuids(remote_uuids)
        self._added, self._removed = self._load()

    @classmethod
    def instance(cls) -> "Favorites":
        if cls._instance is None:
            from fsgs.Database import Database

            path = os.path.join(FSGSDirectories.get_data_dir(), FAVORITES_FILE_NAME)
            cls._instance = cls(path, Database.instance().get_favorites_list_game_uuids())
        return cls._instance

    def set_remote_uuids(self, remote_uuids: list[str]) -> None:
        self._remote = set(remote_uuids)

    def uuids(self) -> list[str]:
        uuids = list(self._added)
        uuids.extend(sorted(self._remote.difference(self._removed, self._added)))
        return uuids

    def contains(self, uuid: str) -> bool:
        return uuid in self._added or (uuid in self._remote and uuid not in self._removed)

    def toggle(self, uuid: str) -> bool:
        """Adds the game, or removes it if it is a favorite already. Returns whether the game is
        a favorite now."""
        if self.contains(uuid):
            if uuid in self._added:
                self._added.remove(uuid)
            if uuid in self._remote:
                self._removed.append(uuid)
        else:
            if uuid in self._removed:
                self._removed.remove(uuid)
            if uuid not in self._remote:
                self._added.append(uuid)
        self._save()
        return self.contains(uuid)

    def _load(self) -> tuple[list[str], list[str]]:
        added: list[str] = []
        removed: list[str] = []
        try:
            with open(self.path, encoding="UTF-8") as f:
                lines = f.read().splitlines()
        except FileNotFoundError:
            return added, removed
        for line in lines:
            line = line.strip()
            if line.startswith(REMOVED_PREFIX):
                uuids, uuid = removed, line[len(REMOVED_PREFIX) :].strip()
            else:
                uuids, uuid = added, line
            if uuid and uuid not in uuids:
                uuids.append(uuid)
        return added, removed

    def _save(self) -> None:
        partial_path = self.path + ".partial"
        with open(partial_path, "w", encoding="UTF-8") as f:
            for uuid in self._added:
                f.write(uuid + "\n")
            for uuid in self._removed:
                f.write(REMOVED_PREFIX + uuid + "\n")
        os.replace(partial_path, self.path)
