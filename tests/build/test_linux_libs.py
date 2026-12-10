"""The Linux download leaves the system's display, sound, driver and GTK
libraries out (build/linux_libs.py), so that they are not mixed with the
user's own copies of the libraries they work with. Run from the repository's
root with:

  python3 -m unittest discover -s tests/build -v
"""

import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from build import linux_libs  # noqa: E402


def make_elf(needed: list[str]) -> bytes:
    """A minimal 64-bit little-endian ELF file with a dynamic section that
    needs the given libraries (DT_NEEDED), and section headers for the
    string table and the dynamic section."""
    strtab = b"\0"
    offsets = []
    for name in needed:
        offsets.append(len(strtab))
        strtab += name.encode() + b"\0"
    dynamic = b"".join(struct.pack("<qQ", 1, offset) for offset in offsets)
    dynamic += struct.pack("<qQ", 0, 0)
    strtab_offset = 64
    dynamic_offset = strtab_offset + len(strtab)
    shoff = dynamic_offset + len(dynamic)
    header = b"\x7fELF" + bytes([2, 1, 1]) + bytes(9)
    header += struct.pack(
        "<HHIQQQIHHHHHH", 3, 183, 1, 0, 0, shoff, 0, 64, 0, 0, 64, 3, 0
    )
    sections = struct.pack("<IIQQQQIIQQ", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    sections += struct.pack(
        "<IIQQQQIIQQ", 0, 3, 0, 0, strtab_offset, len(strtab), 0, 0, 1, 0
    )
    sections += struct.pack(
        "<IIQQQQIIQQ", 0, 6, 0, 0, dynamic_offset, len(dynamic), 1, 0, 8, 16
    )
    return header + strtab + dynamic + sections


def write(root: str, name: str, data: bytes = b"") -> None:
    path = os.path.join(root, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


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
            # GTK 3 and the libraries Qt shares with it
            "libgtk-3.so.0",
            "libgdk-3.so.0",
            "libpango-1.0.so.0",
            "libcairo.so.2",
            "libharfbuzz.so.0",
            "libglib-2.0.so.0",
            "libgobject-2.0.so.0",
            "libgio-2.0.so.0",
            "libpcre2-8.so.0",
            "libfontconfig.so.1",
            "libfreetype.so.6",
        ]:
            with self.subTest(name=name):
                self.assertTrue(linux_libs.is_excluded(name))

    def test_other_libraries_are_bundled(self) -> None:
        for name in [
            "libpython3.14.so.1.0",
            "libQt6XcbQpa.so.6",
            "libz.so.1",
            "libpng16.so.16",
            "libexpat.so.1",
            "libmd.so.0",
            "libmount.so.1",
            "libICE.so.6",
            "libSM.so.6",
            "libcap.so.2",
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
                "libz.so.1",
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
                    "libxcb-cbbede0a.so.1.1.0",
                    "libz.so.1",
                    "pillow.libs/libxcb-cbbede0a.so.1.1.0",
                ],
            )


class ReadNeededTestCase(unittest.TestCase):
    def test_reads_needed_libraries(self) -> None:
        with tempfile.TemporaryDirectory() as dir:
            write(dir, "lib.so", make_elf(["libz.so.1", "libc.so.6"]))
            self.assertEqual(
                linux_libs.read_needed(os.path.join(dir, "lib.so")),
                ["libz.so.1", "libc.so.6"],
            )

    def test_other_files_need_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as dir:
            write(dir, "base_library.zip", b"PK\3\4")
            write(dir, "truncated.so", b"\x7fELF\2\1")
            for name in ["base_library.zip", "truncated.so"]:
                with self.subTest(name=name):
                    path = os.path.join(dir, name)
                    self.assertEqual(linux_libs.read_needed(path), [])


class RemoveUnneededTestCase(unittest.TestCase):
    def test_removes_libraries_nothing_needs(self) -> None:
        with tempfile.TemporaryDirectory() as app:
            internal = os.path.join(app, "_internal")
            # The executable, a Qt plugin and an extension module need some
            # of the libraries; libfribidi only the removed libpango, and
            # libthai only libfribidi.
            write(app, "fs-uae-launcher", make_elf(["libz.so.1"]))
            write(
                internal,
                "PyQt6/Qt6/plugins/platformthemes/libqgtk3.so",
                make_elf(["libQt6Gui.so.6"]),
            )
            write(
                internal,
                "PyQt6/QtGui.abi3.so",
                make_elf(["libQt6Gui.so.6"]),
            )
            write(
                internal,
                "PyQt6/Qt6/lib/libQt6Gui.so.6",
                make_elf(["libpng16.so.16"]),
            )
            write(internal, "PyQt6/Qt6/lib/libQt6Pdf.so.6", make_elf([]))
            write(internal, "libz.so.1", make_elf([]))
            write(internal, "libpng16.so.16", make_elf(["libz.so.1"]))
            write(internal, "libfribidi.so.0", make_elf(["libthai.so.0"]))
            write(internal, "libthai.so.0", make_elf([]))
            # Loaded without anything needing them.
            write(internal, "libpython3.14.so.1.0", make_elf([]))
            write(internal, "lzhlib.cpython-314-x86_64-linux-gnu.so")
            # Pillow's private copy, and PyInstaller's link to it.
            write(internal, "pillow.libs/libxcb-cbbede0a.so.1.1.0")
            os.symlink(
                "pillow.libs/libxcb-cbbede0a.so.1.1.0",
                os.path.join(internal, "libxcb-cbbede0a.so.1.1.0"),
            )

            removed = linux_libs.remove_unneeded(internal)

            self.assertEqual(
                removed,
                [
                    "libfribidi.so.0",
                    "PyQt6/Qt6/lib/libQt6Pdf.so.6",
                    "libthai.so.0",
                ],
            )
            for name in [
                "libz.so.1",
                "libpng16.so.16",
                "libpython3.14.so.1.0",
                "lzhlib.cpython-314-x86_64-linux-gnu.so",
                "libxcb-cbbede0a.so.1.1.0",
                "pillow.libs/libxcb-cbbede0a.so.1.1.0",
                "PyQt6/Qt6/lib/libQt6Gui.so.6",
            ]:
                with self.subTest(name=name):
                    self.assertTrue(
                        os.path.lexists(os.path.join(internal, name))
                    )


if __name__ == "__main__":
    unittest.main()
