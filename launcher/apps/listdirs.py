import fsboot
from fsbc.settings import Settings
from fsgs.FSGSDirectories import FSGSDirectories

"""
Debug script used to dump information about the directories
"""


def app_main():
    Settings.instance().verbose = False
    Settings.instance().load()
    print("lookup", fsboot.lookup())
    print("paths_ini", fsboot.paths_ini())
    print("base_dir", FSGSDirectories.get_base_dir())
    print("settings_file", Settings.instance().path)
    print("cache_dir", FSGSDirectories.get_cache_dir())
    print("cdroms_dir", FSGSDirectories.get_cdroms_dir())
    print("configurations_dir", FSGSDirectories.get_configurations_dir())
    print("controllers_dir", FSGSDirectories.get_controllers_dir())
    print("covers_dir", FSGSDirectories.get_covers_dir())
    print("data_dir", FSGSDirectories.get_data_dir())
    print("databases_dir", FSGSDirectories.databases_dir())
    print("downloads_dir", FSGSDirectories.downloads_dir())
    print("floppies_dir", FSGSDirectories.get_floppies_dir())
    print("hard_drives_dir", FSGSDirectories.get_hard_drives_dir())
    print("images_dir", FSGSDirectories.images_dir())
    print("keyboards_dir", FSGSDirectories.get_keyboards_dir())
    print("kickstarts_dir", FSGSDirectories.get_kickstarts_dir())
    print("launcher_dir", FSGSDirectories.get_launcher_dir())
    print("logs_dir", FSGSDirectories.get_logs_dir())
    print("plugins_dir", FSGSDirectories.get_plugins_dir())
    print("save_states_dir", FSGSDirectories.get_save_states_dir())
    print("saves_dir", FSGSDirectories.saves_dir())
    print("screenshots_dir", FSGSDirectories.get_screenshots_dir())
    print(
        "screenshots_output_dir",
        FSGSDirectories.screenshots_output_dir(create=False),
    )
    print("themes_dir", FSGSDirectories.get_themes_dir())
    print("titles_dir", FSGSDirectories.get_titles_dir())
    print("whdload_dir", FSGSDirectories.get_whdload_dir())
