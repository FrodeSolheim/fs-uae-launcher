import fsui
from fsgameutil import whdloadsupport
from fsgs.amiga import whdload
from launcher.i18n import gettext
from launcher.launcher_settings import LauncherSettings
from launcher.option import Option
from launcher.settings.settings_page import SettingsPage


class WHDLoadSettingsPage(SettingsPage):
    def __init__(self, parent):
        super().__init__(parent)
        icon = fsui.Icon("settings", "pkg:workspace")
        # gettext("WHDLoad Settings")
        title = gettext("WHDLoad")
        subtitle = gettext("Options for WHDLoad support in FS-UAE Launcher")
        self.add_header(icon, title, subtitle)

        label = fsui.MultiLineLabel(
            self,
            gettext(
                "The following options only apply when you use the automatic "
                "WHDLoad support in FS-UAE Launcher, for example in relation with "
                "the online game database."
            ),
            640,
        )
        self.layout.add(label, fill=True, margin_top=0)

        self.add_whdload_version_option()
        self.add_option("whdload_preload")
        self.add_option("whdload_splash_delay")
        self.add_option("whdload_quit_key")

        # label = fsui.Label(
        #     self, gettext("Directory for WHDLoad.key file (if you have it):"))
        # self.layout.add(label, margin_top=10)
        # hor_layout = fsui.HorizontalLayout()
        # self.layout.add(hor_layout, margin_top=4, fill=True)
        # label = fsui.Label(
        #     self, FSGSDirectories.get_base_dir())
        # hor_layout.add_spacer(0, expand=True)
        # hor_layout.add(label)

    def add_whdload_version_option(self):
        """The default WHDLoad version: the known versions and those found in
        Resources/WHDLoad, newest first, and the one set if it is neither."""
        roots = whdload.resource_roots()
        versions = list(reversed(whdloadsupport.listed_versions(roots)))
        current = LauncherSettings.get(Option.WHDLOAD_VERSION)
        if current and current not in versions:
            versions.insert(0, current)
        option = Option.get(Option.WHDLOAD_VERSION)
        option["default"] = whdload.default_whdload_version
        option["values"] = [(version, version) for version in versions]
        self.add_option(Option.WHDLOAD_VERSION)
        label = fsui.MultiLineLabel(
            self,
            gettext(
                "A WHDLoad version that is not in Resources/WHDLoad is "
                "downloaded when a game first needs it. A game's "
                "configuration can choose another version."
            ),
            640,
        )
        self.layout.add(label, fill=True, margin_top=0, margin_bottom=10)
