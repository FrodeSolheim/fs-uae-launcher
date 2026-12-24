from arcade.notification import Notification
from arcade.resources import gettext
from fsbc import settings
from fsgs.favorites import Favorites
from fsgs.option import Option as LauncherOption
from fsui.qt import QDateTime, QLocale

FAVORITE_NOTIFICATION_DURATION = 2.0
SAVED_STATE_TIME_FORMAT = "d MMM HH:mm"


class Option(object):
    def __init__(self):
        self.priority = 0.0
        self.group = False
        self.title = "Option Title"
        self.subtitle = ""

    def activate(self):
        pass

    @classmethod
    def create_play_option(cls):
        return PlayOption()

    @classmethod
    def create_resume_option(cls, slot, saved_at):
        return ResumeOption(slot, saved_at)

    @classmethod
    def create_favorite_option(cls, uuid):
        return FavoriteOption(uuid)

    @classmethod
    def create_config_option(cls):
        return ConfigOption()

    @classmethod
    def create_screen_option(cls):
        return ScreenOption()

    @classmethod
    def create_aspect_option(cls):
        return AspectOption()

    @classmethod
    def create_group(cls, title, priority=0.0):
        option = Option()
        option.priority = priority
        option.title = title
        option.group = True
        return option


class PlayOption(Option):
    state_slot = 0

    def __init__(self):
        Option.__init__(self)
        self.priority = -2.0
        self.title = "Play Game"
        self.subtitle = "Play Game"

    def activate(self):
        print("PlayItem.activate")
        return "PLAY"


class ResumeOption(PlayOption):
    def __init__(self, slot, saved_at):
        PlayOption.__init__(self)
        self.state_slot = slot
        language = settings.get(LauncherOption.LANGUAGE)
        locale = QLocale(language) if language else QLocale.system()
        self.title = gettext("Resume {0}").format(
            locale.toString(
                QDateTime.fromSecsSinceEpoch(int(saved_at)),
                SAVED_STATE_TIME_FORMAT,
            )
        )


class FavoriteOption(Option):
    def __init__(self, uuid):
        Option.__init__(self)
        self.priority = -1.5
        self.uuid = uuid
        self.update_title()

    def update_title(self):
        if Favorites.instance().contains(self.uuid):
            self.title = gettext("Remove from Favorites")
        else:
            self.title = gettext("Add to Favorites")

    def activate(self):
        if Favorites.instance().toggle(self.uuid):
            Notification(gettext("Added to Favorites"), duration=FAVORITE_NOTIFICATION_DURATION)
        else:
            Notification(gettext("Removed from Favorites"), duration=FAVORITE_NOTIFICATION_DURATION)
        self.update_title()


class ConfigOption(Option):
    def __init__(self):
        Option.__init__(self)
        self.priority = -1.0
        self.title = "CONFIGURATION NAME"
        self.subtitle = "Choose Configuration"

    def activate(self):
        print("ChooseConfigItem.activate")
        return []


class AspectOption(Option):
    def __init__(self):
        Option.__init__(self)
        self.priority = 98.0
        self.title = "FILL ENTIRE DISPLAY"
        self.subtitle = "Display Configuration"

    def activate(self):
        print("AspectItem.activate")
        return []


class ScreenOption(Option):
    def __init__(self):
        Option.__init__(self)
        self.priority = 99.9
        self.title = "FULL-SCREEN 50HZ V"
        self.subtitle = "Screen Configuration"

    def activate(self):
        print("DisplayItem.activate")
        return []
