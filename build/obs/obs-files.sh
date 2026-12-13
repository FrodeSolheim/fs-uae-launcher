#!/bin/sh
#
# Makes the files the OBS packages are built from, besides the source tarball itself, from a
# source tarball (fs-uae-launcher-<version>.tar.xz, made by `python -m build source` or
# make dist-xz).
#
# Usage: build/obs/obs-files.sh <source tarball> <output directory>
#
# The files, small, with names without the version, which the dist workflow puts in the GitHub
# release (and the dev pre-release) next to the source tarball:
#
# - fs-uae-launcher.spec, the tarball's: its Source0 is the URL of the tarball in that release.
# - fs-uae-launcher.dsc, for OBS's debtransform, without a list of files: DEBTRANSFORM-TAR names
#   the source tarball and DEBTRANSFORM-FILES-TAR the debian folder, and debtransform makes the
#   Debian source package from them when OBS builds (fs-uae-launcher_<package version>.orig.tar.gz
#   and .debian.tar.gz).
# - debian.tar.xz, the tarball's debian folder. The name matters: OBS runs debtransform only when
#   a source file's name starts with "debian.".
#
# The OBS package fetches the three files with its source services (download_url) and the tarball
# named in the spec (download_files), when the dist workflow triggers them (see
# docs/builds-and-releases.md, "OBS packages"). The package version is the version with ~ for -
# (make dist writes it into the tarball's debian/changelog and spec). Needs tar, xz and dpkg-dev.

set -e

if [ $# -ne 2 ]; then
    echo "Usage: $0 <source tarball> <output directory>" >&2
    exit 2
fi
TARBALL_NAME="$(basename "$1")"
TARBALL="$(cd "$(dirname "$1")" && pwd)/$TARBALL_NAME"
mkdir -p "$2"
OUTPUT_DIR="$(cd "$2" && pwd)"

WORK_DIR="$(mktemp -d)"
trap 'rm -Rf "$WORK_DIR"' EXIT
cd "$WORK_DIR"
tar xJf "$TARBALL"
# The tarball has the one folder fs-uae-launcher-<version>.
SOURCE_DIR="$(ls)"
PACKAGE_VERSION="$(sed -n '1s/^fs-uae-launcher (\(.*\)-0) .*/\1/p' "$SOURCE_DIR/debian/changelog")"
if [ -z "$PACKAGE_VERSION" ]; then
    echo "Error: no package version in $SOURCE_DIR/debian/changelog" >&2
    exit 1
fi

# dpkg-source writes the .dsc's fields from debian/ (without running debian/rules, so no build
# dependencies are needed); the files it lists are left out, since debtransform makes them.
ln -s "$TARBALL" "fs-uae-launcher_$PACKAGE_VERSION.orig.tar.xz"
dpkg-source -b "$SOURCE_DIR" > /dev/null
awk '
    /^(Files|Checksums-[A-Za-z0-9]+):/ { skip = 1; next }
    skip && /^ / { next }
    { skip = 0 }
    /^$/ && !done {
        print "DEBTRANSFORM-TAR: " tarball
        print "DEBTRANSFORM-FILES-TAR: debian.tar.xz"
        done = 1
    }
    { print }
    END {
        if (!done) {
            print "DEBTRANSFORM-TAR: " tarball
            print "DEBTRANSFORM-FILES-TAR: debian.tar.xz"
        }
    }
' tarball="$TARBALL_NAME" "fs-uae-launcher_$PACKAGE_VERSION-0.dsc" \
    > "$OUTPUT_DIR/fs-uae-launcher.dsc"

(cd "$SOURCE_DIR" && tar cfJ "$OUTPUT_DIR/debian.tar.xz" debian)
cp "$SOURCE_DIR/fs-uae-launcher.spec" "$OUTPUT_DIR/fs-uae-launcher.spec"
echo "Made fs-uae-launcher.spec, fs-uae-launcher.dsc and debian.tar.xz for" \
    "$TARBALL_NAME ($PACKAGE_VERSION) in $OUTPUT_DIR"
