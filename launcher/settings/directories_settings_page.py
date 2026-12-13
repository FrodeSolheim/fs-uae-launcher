import html
import os

import fsboot
import fsui
from launcher.i18n import gettext
from launcher.settings.settings_page import SettingsPage


def disabled_reason(source):
    """Why the data folder cannot be changed here, by what chose it
    (fsboot.base_dir_source), or None."""
    if source == "option":
        return gettext("The data folder was chosen on the command line (--base-dir).")
    if source == "portable":
        return gettext("The data folder is the portable folder (Portable.ini).")
    if source == "environment":
        return gettext("The data folder was chosen by the FS_UAE_BASE_DIR environment variable.")
    return None


class DirectoriesSettingsPage(SettingsPage):
    """The Folders page: the data folder (the base directory), which the
    user can change from the next start, as in FS-UAE 5."""

    def __init__(self, parent):
        super().__init__(parent)
        icon = fsui.Icon("folder-settings", "pkg:workspace")
        self.add_header(icon, gettext("Folders"), gettext("Where FS-UAE Launcher keeps your files"))

        self.add_section(gettext("Data folder"))
        label = fsui.MultiLineLabel(
            self,
            gettext(
                "FS-UAE Launcher and FS-UAE keep your files (Kickstart ROMs, "
                "configurations, disk images, save states and the settings) "
                "in the data folder. It was called the base directory before "
                "version 3.3.0."
            ),
            640,
        )
        self.layout.add(label, fill=True)

        self.current_label = fsui.Label(self, "")
        self.layout.add(self.current_label, fill=True, margin_top=10)
        self.next_label = fsui.Label(self, "")
        self.layout.add(self.next_label, fill=True, margin_top=4)

        buttons = fsui.HorizontalLayout()
        self.layout.add(buttons, fill=True, margin_top=10)
        self.change_button = fsui.Button(self, gettext("Change…"))
        self.change_button.activated.connect(self.on_change_button)
        buttons.add(self.change_button)
        self.default_button = fsui.Button(self, gettext("Use default"))
        self.default_button.activated.connect(self.on_default_button)
        buttons.add(self.default_button, margin_left=10)
        buttons.add_spacer(0, expand=True)

        self.note_label = fsui.MultiLineLabel(self, "", 640)
        self.layout.add(self.note_label, fill=True, margin_top=10)
        self.update_folders()

    def update_folders(self):
        current = fsboot.base_dir()
        source = fsboot.base_dir_source()
        self.current_label.set_text(
            gettext("The data folder: {path}").format(path=html.escape(current))
        )
        reason = disabled_reason(source)
        if reason:
            self.next_label.set_text("")
            self.change_button.set_enabled(False)
            self.default_button.set_enabled(False)
            self.note_label.set_text(reason)
            return
        next_dir = fsboot.next_base_dir()
        if os.path.normcase(next_dir) != os.path.normcase(current):
            self.next_label.set_text(
                gettext("From the next start: {path}").format(path=html.escape(next_dir))
            )
        else:
            self.next_label.set_text("")
        self.change_button.set_enabled(True)
        self.default_button.set_enabled(fsboot.read_custom_path(fsboot.BASE_DIR_FILE) is not None)
        self.note_label.set_text(
            gettext(
                "A new data folder is used from the next start: restart "
                "FS-UAE Launcher for the change to take effect. Nothing is "
                "moved: move your files and Settings.ini yourself if you want "
                "them in the new folder."
            )
        )

    def on_change_button(self):
        path = fsui.pick_directory(
            parent=self.get_window(),
            message=gettext("Choose the data folder"),
            directory=fsboot.next_base_dir(),
        )
        if not path:
            return
        self.save(path)

    def on_default_button(self):
        self.save(None)

    def save(self, path):
        try:
            fsboot.save_base_dir(path)
        except OSError as e:
            fsui.show_error(
                gettext("Could not save the data folder: {error}").format(error=e),
                parent=self.get_window(),
            )
        self.update_folders()
