from __future__ import annotations


class PanePresenter:
    """Resuelve decisiones de layout para el panel principal y resize."""

    INITIAL_SPLIT_RATIO = 0.65
    RESIZE_DEBOUNCE_MS = 120
    _MIN_VALID_WIDTH = 1

    @classmethod
    def initial_split_target(cls, content_width: int, window_width: int) -> int | None:
        base_width = cls._base_width(content_width, window_width)
        if base_width <= cls._MIN_VALID_WIDTH:
            return None
        return int(base_width * cls.INITIAL_SPLIT_RATIO)

    @classmethod
    def resize_debounce_ms(cls) -> int:
        return cls.RESIZE_DEBOUNCE_MS

    @staticmethod
    def should_handle_resize(is_root_widget: bool) -> bool:
        return is_root_widget

    @staticmethod
    def _base_width(content_width: int, window_width: int) -> int:
        if content_width > PanePresenter._MIN_VALID_WIDTH:
            return content_width
        if window_width > PanePresenter._MIN_VALID_WIDTH:
            return window_width
        return 0
