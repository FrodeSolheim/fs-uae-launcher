import weakref


class Group(object):
    def __init__(self, parent):
        self._parent = weakref.ref(parent)
        if hasattr(parent, "_window"):
            # noinspection PyProtectedMember
            self._window = parent._window
        self.position = (0, 0)
        self.__visible = True
        # A group has no Qt widget of its own: on_destroy runs when its container is destroyed.
        # The connection holds the group weakly, so that it does not keep the group alive.
        group = weakref.ref(self)

        def container_destroyed(*_):
            destroyed_group = group()
            if destroyed_group is not None:
                destroyed_group.on_destroy()

        self.get_container().destroyed.connect(container_destroyed)

    @property
    def parent(self):
        return self._parent()

    # def show_or_hide(self, show):
    #     self.__visible = show

    def is_visible(self):
        return self.__visible

    def on_destroy(self):
        pass

    def get_window(self):
        return self.parent.get_window()

    def get_container(self):
        return self.parent.get_container()

    def get_min_width(self):
        return self.layout.get_min_width()

    def get_min_height(self):
        return self.layout.get_min_height()

    def set_position(self, position):
        self.position = position
        if self.layout:
            self.layout.set_position(position)

    def set_size(self, size):
        if self.layout:
            self.layout.set_size(size)

    def set_position_and_size(self, position, size):
        self.position = position
        if self.layout:
            self.layout.set_position_and_size(position, size)
