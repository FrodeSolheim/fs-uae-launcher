"""The Linux download leaves the system's display, sound and driver libraries
out (build/linux_libs.py), so that they are not mixed with the user's own
copies of the libraries they work with. Run from the repository's root with:

  python3 -m unittest discover -s tests/build -v
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from build import linux_libs  # noqa: E402


class IsExcludedTestCase(unittest.TestCase):
    def test_system_libraries_are_excluded(self) -> None:
        for name in [
            "libxkbcommon.so.0",
            "libxkbcommon-x11.so.0",
            "libX11.so.6",
            "libX11-xcb.so.1",
            "libXau.so.6",
            "libxcb-shm.so.0",
            "libdbus-1.so.3",
            "libwayland-client.so.0",
            "libstdc++.so.6",
            "libgcc_s.so.1",
            "libGL.so.1",
            "libEGL_mesa.so.0",
            "libdrm.so.2",
            "ld-linux-x86-64.so.2",
        ]:
            with self.subTest(name=name):
                self.assertTrue(linux_libs.is_excluded(name))

    def test_other_libraries_are_bundled(self) -> None:
        for name in [
            "libpython3.14.so.1.0",
            "libQt6XcbQpa.so.6",
            "libglib-2.0.so.0",
            "libgtk-3.so.0",
            "libfontconfig.so.1",
            "libz.so.1",
            "libmd.so.0",
            "libmount.so.1",
            "libICE.so.6",
            "libSM.so.6",
            "libcap.so.2",
            "libcairo.so.2",
        ]:
            with self.subTest(name=name):
                self.assertFalse(linux_libs.is_excluded(name))

    def test_wheel_copies_are_bundled(self) -> None:
        # Pillow's own copies, which only Pillow loads.
        self.assertFalse(linux_libs.is_excluded("libxcb-cbbede0a.so.1.1.0"))
        self.assertFalse(linux_libs.is_excluded("libXau-7926f62a.so.6.0.0"))


class RemoveExcludedTestCase(unittest.TestCase):
    def test_removes_only_excluded_libraries_in_library_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as internal:
            files = [
                "libxkbcommon.so.0",
                "libX11.so.6",
                "libglib-2.0.so.0",
                "pillow.libs/libxcb-cbbede0a.so.1.1.0",
                "PyQt6/Qt6/lib/libQt6XcbQpa.so.6",
                "PyQt6/Qt6/lib/libxkbcommon.so.0",
                "PyQt6/Qt6/plugins/wayland-graphics-integration-client/"
                "libdrm-egl-server.so",
            ]
            for name in files:
                path = os.path.join(internal, name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                Path(path).touch()
            # PyInstaller's link to Pillow's copy, at the top.
            os.symlink(
                "pillow.libs/libxcb-cbbede0a.so.1.1.0",
                os.path.join(internal, "libxcb-cbbede0a.so.1.1.0"),
            )

            removed = linux_libs.remove_excluded(internal)

            self.assertEqual(
                removed,
                [
                    "libX11.so.6",
                    "libxkbcommon.so.0",
                    "PyQt6/Qt6/lib/libxkbcommon.so.0",
                ],
            )
            left = sorted(
                os.path.relpath(os.path.join(dir, name), internal)
                for dir, _, names in os.walk(internal)
                for name in names
            )
            self.assertEqual(
                left,
                [
                    "PyQt6/Qt6/lib/libQt6XcbQpa.so.6",
                    "PyQt6/Qt6/plugins/wayland-graphics-integration-client/"
                    "libdrm-egl-server.so",
                    "libglib-2.0.so.0",
                    "libxcb-cbbede0a.so.1.1.0",
                    "pillow.libs/libxcb-cbbede0a.so.1.1.0",
                ],
            )


if __name__ == "__main__":
    unittest.main()
