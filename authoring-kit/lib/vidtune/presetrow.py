"""Qt surface for the presets: the route menu.

The logic lives in presets.py; this file is only how it is shown.

  RouteMenuButton  a MOMENTARY menu. Routes are mutually exclusive, but
                   nothing here ever claims a route is "active" - the
                   user is free to edit any knob afterwards, and a
                   control showing a persistent current preset would be
                   lying the moment they did. Pressing it stamps values
                   and the menu is gone. Each route states what it will
                   change BEFORE it is chosen: a route that would
                   overwrite an explicitly-set shape shows that as one
                   of its own delta lines.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from . import presets, theme

CHOOSE_TEXT = "choose a route..."


class _RouteItem(QWidget):
    """One route inside the menu: its label, and under it the deltas
    applying it would produce against the current settings.

    A QWidgetAction rather than a plain QAction because a QAction is one
    run of text in one colour, which would give the label and its deltas
    equal billing. QMenu still owns dismissal, Escape and positioning -
    only the item's content is custom."""

    clicked = Signal(str)          # route key

    def __init__(self, route, delta_lines, indent=False, top_gap=False,
                 size_line=None, parent=None):
        super().__init__(parent)
        self._key = route.key
        self.setCursor(Qt.PointingHandCursor)

        label = QLabel(route.label)
        label.setFont(theme.ui_font(9.5, bold=not indent))
        label.setStyleSheet(
            f"color: {theme.INK_DIM if indent else theme.INK}; background: transparent;")

        deltas = QLabel("   ".join(delta_lines))
        deltas.setFont(theme.figure_font(8.5))
        deltas.setStyleSheet(
            f"color: {theme.INK_FAINT}; background: transparent;")

        box = QVBoxLayout(self)
        left = theme.GAP_ZONE + theme.GAP_PANE if indent else theme.GAP_PANE
        # A route and its framing variants are one decision, so they sit
        # tight together; the air goes BETWEEN routes instead.
        box.setContentsMargins(left, theme.GAP_PANE if top_gap else theme.UNIT + 1,
                               theme.GAP_PANE, theme.UNIT + 1)
        box.setSpacing(1)
        box.addWidget(label)
        box.addWidget(deltas)
        self.size_label = None
        if size_line:
            self.size_label = QLabel(size_line)
            self.size_label.setFont(theme.ui_font(8.5))
            self.size_label.setStyleSheet(
                f"color: {theme.INK_DIM}; background: transparent;")
            box.addWidget(self.size_label)
        self.setAutoFillBackground(True)
        self._paint(False)

    def _paint(self, hover):
        self.setStyleSheet(
            f"_RouteItem {{ background: {theme.RAISED if hover else 'transparent'}; }}")

    def enterEvent(self, event):
        self._paint(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._paint(False)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.rect().contains(
                event.position().toPoint()):
            self.clicked.emit(self._key)
        super().mouseReleaseEvent(event)


class RouteMenuButton(QPushButton):
    """Opens the route menu. `context()` must return the live
    (settings, kit_base) pair - the menu is rebuilt on EVERY open,
    because every delta line is relative to whatever the panel holds
    right now."""

    route_chosen = Signal(str)

    def __init__(self, context, seconds_for=None, fps_given_for=None, parent=None):
        super().__init__(CHOOSE_TEXT, parent)
        self._context = context
        # settings -> clip length in seconds, or None when unknown
        self._seconds_for = seconds_for or (lambda settings: None)
        # settings -> the build's vector carries --fps (presets.size_text), None: unknown
        self._fps_given_for = fps_given_for or (lambda settings: None)
        self.setToolTip(
            "apply a route from the Video page of the manual - resets the "
            "route knobs to kit defaults first, leaving prefilter and trim "
            "alone")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # Left-aligned, because it spans the full value column: centred
        # text on a control this wide reads as a big action button
        # rather than as something that opens a list. The trailing
        # ellipsis in CHOOSE_TEXT is the rest of that signal.
        self.setStyleSheet(
            f"text-align: left; padding-left: {theme.GAP_ROW}px;")
        self.clicked.connect(self._open)

    def _open(self):
        settings, kit_base = self._context()
        menu = QMenu(self)
        menu.setStyleSheet(f"QMenu {{ background: {theme.PANEL}; "
                           f"border: 1px solid {theme.EDGE_LIT}; padding: "
                           f"{theme.UNIT}px; }}")
        self._fill(menu, settings, kit_base)
        menu.exec(self.mapToGlobal(self.rect().bottomLeft()))

    def _fill(self, menu, settings, kit_base):
        self._add(menu, presets.AUTO_ROUTE, settings, kit_base, indent=False)
        for route in presets.ROUTES:
            self._add(menu, route, settings, kit_base, indent=False, top_gap=True)
            for variant in route.variants:
                self._add(menu, variant, settings, kit_base, indent=True)

    def _add(self, menu, route, settings, kit_base, indent, top_gap=False):
        lines = presets.format_deltas(
            presets.route_deltas(settings, kit_base, route))
        after = presets.apply_route(settings, kit_base, route)
        # Auto's size is the encoder's choice: its blurb says so
        size = None if route is presets.AUTO_ROUTE \
            else presets.size_text(after, self._seconds_for(after), self._fps_given_for(after))
        item = _RouteItem(route, lines, indent=indent, top_gap=top_gap,
                          size_line=size)
        item.setToolTip(route.blurb)
        item.clicked.connect(self.route_chosen.emit)
        item.clicked.connect(menu.close)
        action = QWidgetAction(menu)
        action.setDefaultWidget(item)
        menu.addAction(action)


