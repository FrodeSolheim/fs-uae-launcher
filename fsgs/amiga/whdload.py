import logging
import os
import struct
from pathlib import Path
from typing import BinaryIO, DefaultDict, Dict, List

import fsgameutil.resources
from fsbc import settings
from fsgameutil.whdloadsupport import DEFAULT_VERSION
from fsgs.archive import Archive
from fsgs.FSGSDirectories import FSGSDirectories
from fsgs.option import Option

SLAVE_HEADER = struct.Struct(">L8sHHLLHHHBBLHHHHLH")
SLAVE_ID = b"WHDLOADS"
SLAVE_NEEDS_68020 = 1 << 4
SLAVE_NEEDS_AGA = 1 << 5
SLAVE_VERSION_WITH_KICKSTART = 16
SLAVE_KICKSTART_LIST = 0xFFFF
KICKSTARTS_FOR_68000 = {"33180.a500", "34005.a500"}
MODELS_WITH_68000 = {"A500", "A500+", "A600", "A1000"}


def should_disable_drive_click() -> bool:
    """Check if drive clicks should be disabled when generating a config."""
    return True


def create_prefs_file(config: DefaultDict[str, str], path: str) -> bool:
    """Write a WHDLoad.prefs respecting options from config.

    Returns true if the prefs file was created.
    """
    if config[Option.NETPLAY_GAME]:
        # The options below are commonly retrieved from settings, not
        # config, and settings are not synced in net play, so we use
        # default settings.
        logging.info("[WHDLOAD] No WHDLoad overrides in net play mode")
        return False
    prefs = default_whdload_prefs
    splash_delay = config[Option.WHDLOAD_SPLASH_DELAY]
    if splash_delay:
        prefs = prefs.replace(";SplashDelay=0", "SplashDelay={}".format(int(splash_delay)))

    quit_key = config[Option.WHDLOAD_QUIT_KEY]
    if quit_key:
        prefs = prefs.replace(";QuitKey=$45", "QuitKey=${}".format(quit_key.upper()))

    # Make sure the data is CRLF line terminated.
    prefs = prefs.replace("\r\n", "\n").replace("\n", "\r\n")
    with open(path, "wb") as f:
        f.write(prefs.encode("ISO-8859-1"))
    return True


def read_slave_kickstarts(slave: bytes, name_offset: int, crc: int) -> List[str]:
    """Names of the Kickstart images a slave can use, such as 40068.a1200, without "kick"."""

    def read_name(offset: int) -> str:
        return slave[offset : slave.index(b"\0", offset)].decode("ISO-8859-1").lower()

    if not name_offset:
        return []
    if crc != SLAVE_KICKSTART_LIST:
        return [read_name(name_offset)]
    names = []
    while True:
        (crc,) = struct.unpack_from(">H", slave, name_offset)
        if not crc:
            return names
        names.append(read_name(*struct.unpack_from(">H", slave, name_offset + 2)))
        name_offset += 4


def slave_needs_a1200(data: bytes) -> bool:
    """Whether a slave can't run on a 68000 with the Kickstart images that LaunchHandler copies:
    it needs a 68020 or AGA, or it only accepts Kickstart 3.1 images."""
    start = data.find(SLAVE_ID) - 4
    if start < 0:
        return False
    slave = data[start:]
    try:
        header = SLAVE_HEADER.unpack_from(slave)
        version, flags = header[2:4]
        if flags & (SLAVE_NEEDS_68020 | SLAVE_NEEDS_AGA):
            return True
        if version < SLAVE_VERSION_WITH_KICKSTART:
            return False
        name_offset, _size, crc = header[-3:]
        kickstarts = read_slave_kickstarts(slave, name_offset, crc)
    except (struct.error, ValueError):
        logging.warning("[WHDLOAD] Could not read the slave's header")
        return False
    return bool(kickstarts) and KICKSTARTS_FOR_68000.isdisjoint(kickstarts)


def use_a1200(config: DefaultDict[str, str]):
    config[Option.AMIGA_MODEL] = "A1200"
    config[Option.CHIP_MEMORY] = ""
    config[Option.SLOW_MEMORY] = ""


def override_config(config: DefaultDict[str, str]):
    if should_disable_drive_click():
        config[Option.FLOPPY_DRIVE_VOLUME_EMPTY] = "0"
    model = settings.get(Option.WHDLOAD_MODEL)
    if model:
        if model == "A1200":
            config[Option.AMIGA_MODEL] = "A1200"
        elif model == "A1200/NONCE":
            # The following slaves do not work with A1200 non-cycle-exact
            # (non-exhaustive list, only some random tests):
            # - Cyber World
            config[Option.AMIGA_MODEL] = "A1200"
            config[Option.ACCURACY] = "0"
        config[Option.CHIP_MEMORY] = ""
        config[Option.SLOW_MEMORY] = ""
        config[Option.FAST_MEMORY] = "8192"


def read_whdload_args_from_info_data(data: bytes) -> List[str]:
    logging.debug("[WHDLOAD] Read WHDLoad args from info data")
    index = data.lower().find(b"slave=") - 1
    if not index:
        return []
    args = []
    parts = data[index:].split(b"\x00\x00\x00\x00")
    for part in parts[:]:
        if len(part) > 2:
            length = part[0]
            # logging.debug("%d", length)
            arg = part[1 : 1 + length - 1]
            if b"***" in arg:
                break
            args.append(arg.decode("ISO-8859-1"))
    return args


def read_whdload_args_from_info_stream(stream: BinaryIO) -> List[str]:
    return read_whdload_args_from_info_data(stream.read())


def strip_whdload_slave_prefix(whdload_args: List[str]) -> List[str]:
    result = []
    for i, arg in enumerate(whdload_args):
        arg = arg.split(";")[0]
        if i == 0 and arg.lower().startswith("slave="):
            arg = arg[6:]
        if not arg.startswith("("):
            result.append(arg)
    return result


def fix_whdload_args(args: List[str]) -> str:
    """Converts args list to string and corrects args for a few icons.

    The corrections remove binary garbage from the end of the arguments list
    (either there's a problem with the icons, or there's a bug in the
    .info "parser", the latter being the most likely.
    """
    args_str = " ".join(args)
    if args_str.startswith("KingsQuestEnhanced.Slave PRELOAD  /\x8c"):
        args_str = "KingsQuestEnhanced.Slave PRELOAD"
    elif args_str.startswith("PsychoKillerCDTV.Slave PRELOAD 3\x11"):
        args_str = "PsychoKillerCDTV.Slave PRELOAD"
    elif args_str.startswith("QuestForGlory.Slave PRELOAD \x00"):
        args_str = "QuestForGlory.Slave PRELOAD"
    elif args_str.startswith("Lorna.Slave PRELOAD \n"):
        args_str = "Lorna.Slave PRELOAD"
    elif args_str.startswith("BrainBlasters.Slave PRELOAD D\x88"):
        args_str = "BrainBlasters.Slave PRELOAD"
    elif args_str.startswith("MikroMortalTennis.slave PRELOAD fÿÝ"):
        args_str = "MikroMortalTennis.slave PRELOAD"
    elif args_str.startswith("BreakOutRevolutionAGA.slave PRELOAD \x0f"):
        args_str = "BreakOutRevolutionAGA.slave PRELOAD"
    elif args_str.startswith("KingsQuestEnhancedMT32.Slave PRELOAD /\x8c"):
        args_str = "KingsQuestEnhancedMT32.Slave PRELOAD"
    elif args_str.startswith("Turbo.Slave PRELOAD \x00"):
        args_str = "Turbo.Slave PRELOAD"
    elif args_str.startswith("WinterChallengeNTSC.slave PRELOAD NTSC î\x00"):
        args_str = "WinterChallengeNTSC.slave PRELOAD NTSC"
    elif args_str.startswith("OscarCD32NTSC.Slave PRELOAD NTSC Ì"):
        args_str = "OscarCD32NTSC.Slave PRELOAD NTSC"
    elif args_str.startswith("AlienBreed.Slave PRELOAD \x11"):
        args_str = "AlienBreed.Slave PRELOAD"
    elif args_str.startswith("LittleComputerPeopleNTSC.Slave PRELOAD NTSC MAG\x00"):
        # FIXME: Should MAG be included?
        args_str = "LittleComputerPeopleNTSC.Slave PRELOAD NTSC"
    return args_str.strip()


def calculate_whdload_args(archive_path: str) -> str:
    """
    This function, as it is currently written, only works if there
    is an .info with the same name as the .slave file. In theory, they
    could be different since the .info file contains a slave=... tool type.
    """
    archive = Archive(archive_path)
    slave_args = {}
    lower_to_name = {}
    for path in archive.list_files():
        path_lower = path.lower()
        if path_lower.rsplit("#/", 1)[1] == "s/startup-sequence":
            logging.info("[WHDLOAD] Found Startup-Sequence, assuming non-WHDLoad archive")
            return ""
        lower_to_name[path_lower] = path
    for path in lower_to_name.values():
        name = os.path.basename(path)
        name_lower = name.lower()
        if name_lower.endswith(".info"):
            try:
                args = read_whdload_args_from_info_stream(archive.open(path))
                args = strip_whdload_slave_prefix(args)
            except Exception as e:
                logging.warning("[WHDLOAD] WARNING: Error reading args: %s", repr(e))
            else:
                if args:
                    archive_name = path.rsplit("#/", 1)[1]
                    logging.debug("[WHDLOAD] %s => %s", archive_name, " ".join(args))
                    slave_args[archive_name] = args
    if len(slave_args) == 0:
        return ""
    if len(slave_args) > 1:
        logging.debug("[WHDLOAD] Multiple WHDLoad icons found")
        for icon, args in slave_args.items():
            if icon.lower() in primary_icons:
                logging.debug("[WHDLOAD] Choosing %s as primary icon", icon)
                return fix_whdload_args(args)
        raise Exception("Multiple slaves found")
    return fix_whdload_args(slave_args.popitem()[1])


def generate_config_for_archive(path: str, model_config: bool = True) -> Dict[str, str]:
    logging.debug("[WHDLOAD] Generate config for archive %s", path)
    config = {}
    whdload_args = ""
    dummy, ext = os.path.splitext(path)
    if ext.lower() in Archive.extensions:
        try:
            whdload_args = calculate_whdload_args(path)
        except Exception:
            logging.exception("[WHDLOAD] Error while calculating WHDLoad args")
    config[Option.WHDLOAD_ARGS] = whdload_args
    if whdload_args and model_config:
        config[Option.AMIGA_MODEL] = "A1200"
        config[Option.FAST_MEMORY] = "8192"
        if should_disable_drive_click():
            config[Option.FLOPPY_DRIVE_VOLUME_EMPTY] = "0"
    return config


# The WHDLoad version when neither the configuration nor the settings choose
# one: fsgameutil's, the same as FS-UAE 5's.
default_whdload_version = DEFAULT_VERSION

# The files a WHDLoad launch needs besides the support archives' (fsgameutil's
# whdloadsupport), by SHA-1.
# noinspection SpellCheckingInspection
support_files = {
    "ebf3a1f53be665bb39a636007fda3b3e640998ba": "C/uae-configuration",
}


def user_resources_dir() -> Path:
    """The user resources folder: Resources in the base directory, where
    support archives are downloaded to and can be put by hand."""
    return Path(FSGSDirectories.get_base_dir(), "Resources")


def resource_roots() -> List[Path]:
    """The folders WHDLoad's support archives are looked for in: the user
    resources folder, then the Resources folder of each plugin (the plugin
    folders in the order plugins are looked for in, each by name)."""
    from fsgs.plugins.pluginmanager import PluginManager

    plugin_folders = []
    for plugins_dir in PluginManager.plugin_path():
        if os.path.isdir(plugins_dir):
            for name in sorted(os.listdir(plugins_dir)):
                plugin_folders.append(Path(plugins_dir, name))
    return fsgameutil.resources.resource_roots(
        user_resources=user_resources_dir(),
        plugin_folders=plugin_folders,
        bundled_resources=None,
    )


default_whdload_prefs = """
; wait for button pressed (slave must support this)
;ButtonWait

; disable cache-ability of Chip-Memory
;ChipNoCache

; path for core dump files
;CoreDumpPath=T:

; raw key code to quit with core dump (debug)
;DebugKey=$5b

; command to execute on WHDLoad startup
;ExecuteStartup=rx offline.rexx

; command to execute on WHDLoad exit
;ExecuteCleanup=rx online.rexx

; selects expert mode
;Expert

; raw key code to enter HrtMon/TK
;FreezeKey=$5d

; use MMU (for 68030)
;MMU

; ignore unwanted auto-vector interrupts
;NoAutoVec

; disable audio filter
;NoFilter

; do not flush memory
;NoFlushMem

; do not allocate memory reverse
;NoMemReverse

; disable the disk write cache
;NoWriteCache

;QuitKey=$45

; wait after reading from disk (1/50 seconds)
;ReadDelay=150

; raw key code to restart
;RestartKey=$5c

; command for Show Regs
;ShowRegs=SYS:Utilities/MuchMore W WL=80 WT=80 WW=582 WH=700

; time to display splash window (1/50 seconds)
;SplashDelay=0

; wait after saving something to disk (1/50 seconds)
;WriteDelay=150
"""
# noinspection SpellCheckingInspection
primary_icons = {
    _.lower()
    for _ in [
        "3DPool/3DPool.info",
        "AigleDOrFr/AigleDOrFr.info",
        "BartVsSpaceMutants2Disk/BartVsSpaceMutants2Disk.info",
        "BattleIsle/BattleIsle.info",
        "BattleIsle/Programm.info",
        "BattleIsle&DataDisks/BattleIsle.info",
        "BattleIsle&DataDisks/BattleIsle.info",
        "BattleIsle&DataDisks/Programm.info",
        "BlackViperCD32/BlackViperCD32.info",
        "Cadaver&CadaverThePayoff/CadaverThePayoff.info",
        "CastleOfDrBrain/CastleOfDrBrain.info",
        "ChaosStrikesBack/ChaosStrikesBack.info",
        "DGeneration/DGeneration.info",
        "DGenerationAGA/DGenerationAGA.info",
        "DGenerationCD32/DGenerationCD32.info",
        "EmeraldMine2/EmeraldMine2.info",
        "Entity/Entity.info",
        "EyeOfTheStorm/EyeOfTheStorm.info",
        "Fuzzball/Fuzzball.info",
        "Genesia/Genesia.info",
        "GenesiaFr/GenesiaFr.info",
        "HardDrivin2/HardDrivin2.info",
        "Historyline/Historyline.info",
        "Historyline/Historyline.info",
        "HistorylineDe/HistorylineDe.info",
        "HistorylineDe/HistorylineDe.info",
        "HistorylineFr/HistorylineFr.info",
        "HistorylineFr/HistorylineFr.info",
        "Jetstrike/Jetstrike.info",
        "JetstrikeAGA/JetstrikeAGA.info",
        "JimmyWillburneFr/JimmyWillburneFr.info",
        "Lemmings21MB/Lemmings21MB.info",
        "Lemmings2512KB/Lemmings2512KB.info",
        "MetalMasters/MetalMasters.info",
        "Might&Magic3/Might&Magic3.info",
        "Might&Magic3/Might&Magic3.info",
        "Might&Magic3De/Might&Magic3De.info",
        "MightAndMagic3/MightAndMagic3.info",
        "MightAndMagic3De/MightAndMagic3De.info",
        "MightAndMagic3De/MightAndMagic3.info",
        "PinballPrelude/PinballPrelude Past.info",
        "PinballPreludeAGA/PinballPreludeAGA Past.info",
        "PinballPreludeAGA/Past.info",
        "RaceDrivin/RaceDrivin.info",
        "SensibleSoccer/SensibleSoccer.info",
        "SensibleSoccer/SensibleSoccer.info",
        "SensibleSoccerEuro/SensibleSoccerEuro.info",
        "SensibleSoccerEuro/SensibleSoccerEuro.info",
        "SensibleSoccerIntEd/SensibleSoccerIntEd.info",
        "SensibleSoccerIntlEd/SensibleSoccerIntlEd.info",
        "SpaceHarrier&RFantasyZone/RFantasyZone.info",
        "SpaceHarrier&RetrnFntZone/ReturnToFantasyZone.info",
        "Superfrog/Superfrog.info",
        "SuperfrogCD32/SuperfrogCD32.info",
        "SuprStrtFtr2TrboAGA/SuprStrtFtr2TrboAGA.info",
        "SuprStrtFtr2TrboCD32/SuprStrtFtr2TrboCD32.info",
        "TubularWorldsECS/TubularWorldsECS.info",
        "TurboTraxArcane/TurboTraxArcane.info",
        "Virocop/Virocop2Meg.info",
        "WalkerCrunched/WalkerCrunched.info",
        "WalkerDecrunched/WalkerDecrunched.info",
    ]
}
