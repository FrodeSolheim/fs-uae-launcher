import fsui
from launcher.i18n import gettext
from launcher.option import Option
from launcher.ui.config.configpanel import ConfigPanel


class ExpansionsPanel(ConfigPanel):
    def __init__(self, parent):
        ConfigPanel.__init__(self, parent)

        heading_label = fsui.HeadingLabel(self, gettext("Expansions"))
        self.layout.add(heading_label, margin=10)
        self.layout.add_spacer(0)

        # self.add_amiga_option(Option.CPU)
        self.add_amiga_option(Option.ACCELERATOR)
        # self.add_amiga_option(Option.ACCELERATOR_MEMORY)
        self.add_amiga_option(Option.BLIZZARD_SCSI_KIT)
        self.add_amiga_option(Option.GRAPHICS_CARD)
        # self.add_amiga_option(Option.GRAPHICS_CARD_MEMORY)
        self.add_amiga_option(Option.SOUND_CARD)
        self.add_amiga_option(Option.NETWORK_CARD)
        self.add_amiga_option(Option.BSDSOCKET_LIBRARY)
