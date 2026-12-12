"""Where WHDLoad's support archives are looked for (fsgs.amiga.whdload): the
user resources folder, then each plugin's Resources folder. Run from the
repository's root with:

  python3 -m unittest discover -s tests/whdload -v
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fsgs.amiga import whdload
from fsgs.FSGSDirectories import FSGSDirectories
from fsgs.plugins.pluginmanager import PluginManager


class ResourceRootsTest(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def roots(self, plugin_path: list) -> list:
        with (
            mock.patch.object(
                FSGSDirectories, "get_base_dir", return_value=str(self.dir)
            ),
            mock.patch.object(
                PluginManager, "plugin_path", return_value=plugin_path
            ),
        ):
            return whdload.resource_roots()

    def test_the_user_resources_folder_first_then_plugins_in_order(
        self,
    ) -> None:
        user_plugins = self.dir / "Plugins"
        bundled_plugins = self.dir / "Bundled" / "Plugins"
        for folder in [
            user_plugins / "B" / "Resources",
            user_plugins / "A" / "Resources",
            user_plugins / "NoResources",
            bundled_plugins / "A" / "Resources",
        ]:
            folder.mkdir(parents=True)
        roots = self.roots(
            [
                str(user_plugins),
                str(self.dir / "Missing"),
                str(bundled_plugins),
            ]
        )
        self.assertEqual(
            roots,
            [
                self.dir / "Resources",
                user_plugins / "A" / "Resources",
                user_plugins / "B" / "Resources",
                bundled_plugins / "A" / "Resources",
            ],
        )

    def test_the_user_resources_folder_need_not_exist(self) -> None:
        self.assertEqual(self.roots([]), [self.dir / "Resources"])


if __name__ == "__main__":
    unittest.main()
