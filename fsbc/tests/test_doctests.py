"""The doctests of the fsbc modules (seven_zip_file and util have some). A
module that no longer imports fails too."""

import doctest
import importlib

MODULES = [
    "fsbc.application",
    "fsbc.debug",
    "fsbc.desktop",
    "fsbc.init",
    "fsbc.logging",
    "fsbc.path",
    "fsbc.paths",
    "fsbc.resources",
    "fsbc.seven_zip_file",
    "fsbc.signal",
    "fsbc.system",
    "fsbc.task",
    "fsbc.user",
    "fsbc.util",
]


def load_tests(loader, tests, pattern):
    for name in MODULES:
        tests.addTests(doctest.DocTestSuite(importlib.import_module(name)))
    return tests
