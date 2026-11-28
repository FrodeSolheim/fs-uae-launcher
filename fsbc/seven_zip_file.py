import shutil
import subprocess

# The 7-Zip command line program: 7z (7-Zip and p7zip), 7zz (7-Zip's own
# builds for Linux and macOS, such as Homebrew's sevenzip) or 7za (the
# standalone version of 7-Zip and p7zip).
seven_zip_exe = (
    shutil.which("7z") or shutil.which("7zz") or shutil.which("7za")
)


class SevenZipFile:
    """Reads a 7z archive with the 7-Zip command line program, with the
    methods of zipfile.ZipFile that the archive handlers use. Names use "/"
    as the separator, and directory names end with "/"."""

    def __init__(self, path, mode="r"):
        if seven_zip_exe is None:
            raise Exception("no 7z executable found")

        assert mode == "r"
        self.path = path

        args = [seven_zip_exe, "l", "-slt", self.path]
        print(args)
        p = subprocess.run(args, stdout=subprocess.PIPE)
        if p.returncode != 0:
            raise Exception("7z status code not 0")
        self.names = self._parse_names(p.stdout.decode("UTF-8", "replace"))
        # sort the name list so directory names are listed before contained
        # files
        self.names.sort()
        print(self.names)

    @staticmethod
    def _parse_names(output):
        """The names of the entries in the output of 7z l -slt: one block per
        entry after the "----------" line (the blocks before it describe the
        archive itself).

        >>> SevenZipFile._parse_names(
        ...     "Path = test.7z\\nType = 7z\\n\\n----------\\n"
        ...     "Path = Dir\\nAttributes = D drwxr-xr-x\\n\\n"
        ...     "Path = Dir\\\\a.txt\\nAttributes = A -rw-r--r--\\n")
        ['Dir/', 'Dir/a.txt']
        """
        names = []
        in_entries = False
        last_name = None
        for line in output.splitlines():
            line = line.strip()
            if line == "----------":
                in_entries = True
            elif not in_entries:
                continue
            elif line.startswith("Path = "):
                # 7-Zip on Windows lists the paths with backslashes.
                last_name = line[7:].replace("\\", "/")
            elif line.startswith("Attributes = "):
                assert last_name
                if line.startswith("Attributes = D"):
                    names.append(last_name + "/")
                else:
                    names.append(last_name)
                last_name = None
        return names

    def namelist(self):
        return self.names

    def read(self, name):
        args = [seven_zip_exe, "x", "-so", self.path, name]
        print(args)
        p = subprocess.run(args, stdout=subprocess.PIPE)
        if p.returncode != 0:
            raise Exception("7z status code not 0")
        return p.stdout

    def getinfo(self, name):
        if name in self.names:
            return {"name:": name}
        raise KeyError("{0} not found in archive".format(name))
