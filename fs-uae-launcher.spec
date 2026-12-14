# Copyright © 2012–2021 Frode Solheim <frode@solheim.dev>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 2 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.

# make dist writes the package version (with ~ for -), the version and the GitHub release the
# source tarball is in (v<version>, or dev for a development build).
%define fsbuild_version 3.3.0
%define fsbuild_unmangled_version 3.3.0
%define fsbuild_release_tag v3.3.0

%define name fs-uae-launcher
%define version %{fsbuild_version}
%define unmangled_version %{fsbuild_unmangled_version}
%define release 1%{?dist}

Summary: Graphical configuration frontend and launcher for FS-UAE
Name: %{name}
Version: %{version}
Release: %{release}
URL: http://fs-uae.net/
# The URL is for OBS's download_files service (see build/obs/obs-files.sh).
Source0: https://github.com/FrodeSolheim/fs-uae-launcher/releases/download/%{fsbuild_release_tag}/%{name}-%{unmangled_version}.tar.xz
License: GPL-2.0+
Group: Applications/Emulators
BuildRoot: %{_tmppath}/%{name}-%{version}-%{release}-buildroot
Prefix: %{_prefix}
BuildArch: noarch
Vendor: Frode Solheim <frode@solheim.dev>
# FS-UAE 3 of the same series (fs-uae will later be FS-UAE 5); ~ so that development versions count.
Requires: fs-uae-3 >= 3.3.0~
Requires: fs-uae-3 < 3.4~
# PyQt6 and PyOpenGL by the names Fedora and openSUSE both generate for Python packages
# (python3-pyqt6 and python3-pyopengl in Fedora, python3-PyQt6 and python3-opengl in openSUSE), as
# python3-pyqt6 and python3-opengl in debian/control.
Requires: python3dist(pyqt6)
Requires: python3dist(pyopengl)
Requires: python3-lhafile >= 0.4.1
Requires: python3-requests
Requires: python3-setuptools
BuildRequires: python3-devel >= 3.10
BuildRequires: python3-lhafile >= 0.4.1
BuildRequires: python3-setuptools

%if 0%{?suse_version}
%global __python  /usr/bin/python3
%global __python3  /usr/bin/python3
%else
%global __python %{__python3}
%endif

%description
FS-UAE Launcher is a graphical configuration program and launcher for FS-UAE.

%package -n fs-uae-arcade
Summary: Fullscreen game browser for FS-UAE
Group: Applications/Emulators
Requires: %{name} = %{version}-%{release}

%description -n fs-uae-arcade
FS-UAE Arcade is a fullscreen Amiga game browser for FS-UAE. It is part of FS-UAE Launcher: this
package adds the fs-uae-arcade command that starts it.

%prep
%setup -n %{name}-%{unmangled_version}

%build
%{__python} setup.py build
make

%install
make install DESTDIR=%{buildroot} prefix=%{_prefix}
rm -Rf %{buildroot}%{_prefix}/share/fs-uae-launcher/OpenGL

%clean
rm -rf %{buildroot}

%files
%defattr(-,root,root,-)
%_bindir/fs-uae-launcher
%_datadir/%{name}/
%_datadir/doc/%{name}/
%_datadir/applications/*.desktop
%_datadir/icons/*/*/*/*.png
%_datadir/locale/*/*/*.mo

%dir %_datadir/icons/hicolor
%dir %_datadir/icons/hicolor/128x128
%dir %_datadir/icons/hicolor/128x128/apps
%dir %_datadir/icons/hicolor/16x16
%dir %_datadir/icons/hicolor/16x16/apps
%dir %_datadir/icons/hicolor/22x22
%dir %_datadir/icons/hicolor/22x22/apps
%dir %_datadir/icons/hicolor/24x24
%dir %_datadir/icons/hicolor/24x24/apps
%dir %_datadir/icons/hicolor/256x256
%dir %_datadir/icons/hicolor/256x256/apps
%dir %_datadir/icons/hicolor/32x32
%dir %_datadir/icons/hicolor/32x32/apps
%dir %_datadir/icons/hicolor/48x48
%dir %_datadir/icons/hicolor/48x48/apps
%dir %_datadir/icons/hicolor/64x64
%dir %_datadir/icons/hicolor/64x64/apps

%doc

%files -n fs-uae-arcade
%defattr(-,root,root,-)
%_bindir/fs-uae-arcade

%changelog
