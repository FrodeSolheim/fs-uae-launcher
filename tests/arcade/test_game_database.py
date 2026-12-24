"""Games of a user's own database can be launched. Run from the repository's
root with:

python3 -m unittest discover -s tests/arcade -v
"""

import json
import unittest
from types import SimpleNamespace
from unittest import mock

from fsgs.amiga import launchhandler
from fsgs.amiga.launchhandler import LaunchHandler

GAME = "One Step Beyond (Amiga, WHDLoad, v1.2)"


class GameDatabaseTestCase(unittest.TestCase):
    def test_the_database_of_the_game_is_used(self):
        files = [{"name": "DH0/Game.slave", "sha1": "1"}]
        user = mock.Mock()
        user.get_game_values_for_uuid.return_value = {"file_list": json.dumps(files)}
        fsgs = SimpleNamespace(game_database={"User/Mine": user}.get)
        handler = LaunchHandler(fsgs, GAME, {}, None)
        with mock.patch.object(launchhandler, "Database") as database:
            find = (database.instance.return_value).find_game_database_for_game_variant
            find.return_value = "User/Mine"
            self.assertEqual(files, handler.get_file_list_for_game_uuid("u"))
            self.assertEqual([], handler.get_cue_sheets_for_game_uuid("u"))


if __name__ == "__main__":
    unittest.main()
