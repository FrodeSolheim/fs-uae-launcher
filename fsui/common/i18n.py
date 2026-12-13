try:
    from launcher.i18n import gettext
except ImportError:

    def gettext(x):
        return x
