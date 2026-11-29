import functools
import sys
from typing import Any

try:
    import PyQt6  # type: ignore # noqa: F401
except ImportError:
    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt5.QtCore import *  # type: ignore # noqa: F403
    from PyQt5.QtCore import Qt, QUrl  # type: ignore

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt5.QtCore import pyqtSignal as QSignal  # type: ignore # noqa: F401

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt5.QtCore import pyqtSignal as Signal  # type: ignore # noqa: F401

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt5.QtGui import *  # type: ignore # noqa: F403
    from PyQt5.QtGui import QColor, QDesktopServices, QFont, QPalette  # type: ignore

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt5.QtOpenGL import *  # type: ignore # noqa: F403

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt5.QtWidgets import *  # type: ignore # noqa: F403
    from PyQt5.QtWidgets import QApplication, QStyleFactory  # type: ignore

    try:
        # noinspection PyUnresolvedReferences, PyPackageRequirements
        from PyQt5.QtX11Extras import *  # type: ignore # noqa: F403
    except ImportError:
        pass

    def qflags(obj: Any) -> int:
        return int(obj)

    def qvalue(obj: Any) -> int:
        return obj

    is_pyqt6 = False

else:
    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt6.QtCore import *  # type: ignore # noqa: F403
    from PyQt6.QtCore import Qt, QUrl

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt6.QtCore import pyqtSignal as QSignal  # noqa: F401

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt6.QtCore import pyqtSignal as Signal  # noqa: F401

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt6.QtGui import *  # type: ignore # noqa: F403
    from PyQt6.QtGui import QColor, QDesktopServices, QFont, QPalette

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt6.QtOpenGL import *  # type: ignore # noqa: F403

    # noinspection PyUnresolvedReferences, PyPackageRequirements
    from PyQt6.QtWidgets import *  # type: ignore # noqa: F403
    from PyQt6.QtWidgets import QApplication, QStyleFactory

    try:
        # noinspection PyUnresolvedReferences, PyPackageRequirements
        from PyQt6.QtX11Extras import *  # type: ignore # noqa: F403
    except ImportError:
        pass

    def qflags(obj: Any) -> int:
        return int(obj.value)

    def qvalue(obj: Any) -> int:
        return obj.value

    is_pyqt6 = True


import fsbc.application
import fsbc.desktop
import fstd.desktop
from fsbc.settings import Settings
from fsgs.option import Option


def open_url_in_browser(url):
    print("[QT] open_url_in_browser", url)
    # noinspection PyCallByClass,PyTypeChecker,PyArgumentList
    QDesktopServices.openUrl(QUrl(url))


def open_folder(path):
    """Opens the folder in the platform's file manager."""
    print("[QT] open_folder", path)
    # noinspection PyCallByClass,PyTypeChecker,PyArgumentList
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


# class QtBaseApplication(QApplication):
#     pass


@functools.lru_cache()
def init_qt():
    # if sys.platform == "darwin":
    #     # qt_plugins_dir = os.path.join(
    #     #     BaseApplication.executable_dir(), "..", "Resources",
    #     #     "qt_plugins")
    #     # print(qt_plugins_dir)
    #     # if os.path.exists(qt_plugins_dir):
    #     #     QApplication.setLibraryPaths([qt_plugins_dir])
    #     if os.path.exists(
    #         os.path.join(
    #             fsboot.executable_dir(), "platforms", "libqcocoa.dylib"
    #         )
    #     ):
    #         # noinspection PyCallByClass,PyTypeChecker,PyArgumentList
    #         QApplication.setLibraryPaths([fsboot.executable_dir()])

    # if getattr(sys, "frozen", False):
    #     # noinspection PyCallByClass,PyTypeChecker,PyArgumentList
    #     QApplication.setLibraryPaths([fsboot.executable_dir()])

    # Should not be necessary with Qt 5.2.x:
    # fix_qt_for_maverick()

    # QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)

    fsbc.desktop.set_open_url_in_browser_function(open_url_in_browser)
    qapplication = QApplication(sys.argv)
    qapplication.setDesktopFileName("fs-uae-launcher")
    initialize_qt_style(qapplication)
    return qapplication


# noinspection PyUnboundLocalVariable
def initialize_qt_style(qapplication):
    # from fsui.qt import QStyleFactory, QPalette, QColor, Qt, QFont
    fusion_variant = ""

    pa = QPalette()

    launcher_theme = Settings.instance().get(Option.LAUNCHER_THEME)
    if launcher_theme == "standard":
        use_fusion_theme = False
    elif launcher_theme == "native":
        # native is an older deprecated name for standard
        use_fusion_theme = False
    elif launcher_theme == "fusion-adwaita":
        use_fusion_theme = True
        fusion_variant = "adwaita"
    elif launcher_theme == "fusion-plain":
        use_fusion_theme = True
    elif launcher_theme == "fusion-dark":
        use_fusion_theme = True
        fusion_variant = "dark"
    elif launcher_theme == "fusion-windows10":
        use_fusion_theme = True
        fusion_variant = "windows10"
    elif launcher_theme == "fws":
        use_fusion_theme = True
        fusion_variant = "fws"
        from fsui.qt.window import FwsWindow

        FwsWindow.set_default()
    else:
        use_fusion_theme = True

        qt_color_scheme_dark = None
        try:
            qt_color_scheme_dark = (
                qapplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
            )
        except Exception:
            # It only works on Qt 6.5 or higher
            pass

        if (
            qt_color_scheme_dark
            or pa.color(QPalette.ColorRole.Window).red() < 128
        ):
            fusion_variant = "dark"
        elif fstd.desktop.is_running_gnome_3():
            fusion_variant = "adwaita"
        elif fstd.desktop.is_running_windows_10():
            fusion_variant = "windows10"

    if "--launcher-theme=fusion-dark" in sys.argv:
        use_fusion_theme = True
        fusion_variant = "dark"

    font = qapplication.font()
    print("FONT: Default is {} {}".format(font.family(), font.pointSize()))

    if use_fusion_theme:
        # noinspection PyCallByClass,PyTypeChecker,PyArgumentList
        qapplication.setStyle(QStyleFactory.create("Fusion"))

        if fusion_variant == "adwaita":
            background = QColor("#f2f2f2")
            pa.setColor(QPalette.ColorRole.Window, background)
            pa.setColor(QPalette.ColorRole.AlternateBase, background)
            pa.setColor(QPalette.ColorRole.Button, background)
            # pa.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))
            pa.setColor(
                QPalette.ColorGroup.Disabled,
                QPalette.ColorRole.Base,
                QColor(241, 241, 241),
            )

            # pa.setColor(QPalette.ColorRole.Window, QColor("#aeaeae"))
            # pa.setColor(QPalette.ColorRole.AlternateBase, QColor("#aeaeae"))
            # pa.setColor(QPalette.ColorRole.Button, QColor("#aeaeae"))

        elif fusion_variant == "fws" or fusion_variant == "windows10":
            pa.setColor(QPalette.ColorRole.Window, QColor(242, 242, 242))
            pa.setColor(
                QPalette.ColorRole.AlternateBase, QColor(242, 242, 242)
            )
            pa.setColor(QPalette.ColorRole.Button, QColor(242, 242, 242))
        elif fusion_variant == "dark":
            pa.setColor(QPalette.ColorRole.Window, QColor(53, 53, 53))
            pa.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
            pa.setColor(QPalette.ColorRole.Base, QColor(25, 25, 25))
            pa.setColor(QPalette.ColorRole.AlternateBase, QColor(53, 53, 53))
            pa.setColor(QPalette.ColorRole.ToolTipBase, Qt.GlobalColor.white)
            pa.setColor(QPalette.ColorRole.ToolTipText, Qt.GlobalColor.white)
            pa.setColor(QPalette.ColorRole.Text, Qt.GlobalColor.white)
            pa.setColor(QPalette.ColorRole.Button, QColor(53, 53, 53))
            pa.setColor(QPalette.ColorRole.ButtonText, Qt.GlobalColor.white)
            pa.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.red)
            pa.setColor(QPalette.ColorRole.Link, QColor(42, 130, 218))
            pa.setColor(QPalette.ColorRole.Highlight, QColor(42, 130, 218))
            pa.setColor(
                QPalette.ColorRole.HighlightedText, Qt.GlobalColor.black
            )
            qapplication.setStyleSheet(
                "QToolTip { color: #ffffff; background-color: #2a82da; "
                "border: 1px solid white; }"
            )

        else:
            background = QColor("#f2f2f2")
            pa.setColor(QPalette.ColorRole.Window, background)
            pa.setColor(QPalette.ColorRole.AlternateBase, background)
            pa.setColor(QPalette.ColorRole.Button, background)

        qapplication.setPalette(pa)

        try:
            launcher_font_size = int(
                Settings.instance().get("launcher_font_size")
            )
        except ValueError:
            if fusion_variant == "fws":
                launcher_font_size = 13
            else:
                launcher_font_size = 0
        if launcher_font_size:
            print("FONT: Override size {}".format(launcher_font_size))
            font.setPointSize(launcher_font_size)
            if fusion_variant == "fws":
                font = QFont("Roboto")
                font.setPointSizeF(10.5)
                font.setHintingPreference(
                    QFont.HintingPreference.PreferNoHinting
                )
            qapplication.setFont(font)

    import fsui

    if use_fusion_theme:
        fsui.theme = "fusion"
        fsui.theme_variant = fusion_variant
