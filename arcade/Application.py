import fsui


class Application(fsui.Application):
    instance = None
    name = None

    @classmethod
    def init(cls, name):
        cls.name = name

    def __init__(self):
        super().__init__(Application.name)
        self.set_icon(fsui.Icon("fs-uae-arcade", "pkg:launcher"))
