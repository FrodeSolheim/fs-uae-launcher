Summary: "WHDLoad version"
Example: 18.5
Type: String

The WHDLoad version a WHDLoad game runs with. In a configuration, it applies
to that game (the game database sets it for some variants); in the settings,
it is the default for every game. Empty uses the default, 19.2,
the same as FS-UAE 5's.
See [WHDLoad support](../whdload-support.md).

Until 3.3.0 this option was x_whdload_version; a configuration or
Settings.ini with the old name is still read, and saved with the new one.
