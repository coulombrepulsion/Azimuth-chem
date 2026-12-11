"""One style sheet for both themes; the theme is switched by a property of the windows.

§1 PURPOSE
    Switching the theme by QApplication.setStyleSheet takes every widget of the program (≈1500, the hidden sections
    and windows too) through a new style: ≈1.1–1.2 s for the window of the sections alone, whatever the text. Taking
    all the widgets through polish again costs ≈0.16 s, so both themes live in one sheet and a property switches them.
§2 ALGORITHM
    both(light, dark): the light sheet as it is, then every rule of the dark sheet with each selector S written twice —
    `*[azimuthDark="true"] S` (a widget inside a dark window) and, for a selector of one compound, S with the attribute
    put before its pseudo-states and subcontrols (the window itself, a menu). A dark rule has one attribute more than
    its light twin, so in a dark window it wins whatever the light rules are, and the dark rules among themselves
    keep the order and the weights of the dark sheet: a dark window looks as under the dark sheet alone (checked
    pixel by pixel on the pages of Compass, Sextant and Spectrum).
    mark(app, dark): the property on every top-level window whose value differs, off on every widget that is not a
    window (any more), then unpolish + polish of the widgets of those windows; the bars of tabs among them are then
    told that the style changed (QEvent.StyleChange) — they keep the sizes of their tabs otherwise.
    A window shown later (a dialog without a parent) gets it from watch(app): QGuiApplication.focusWindowChanged — a
    signal, not an event filter of the application (a Python filter of the whole application crashed Qt).
    Widgets made later inside a marked window match by the descendant form at their first polish.
§3 APPLICATIONS
    azimuth/app.py Studio._apply_theme.
§4 SPECIFICATION
    PROPERTY; both(light, dark) -> str; mark(app, dark, defer=False) -> number of windows changed; flush();
    pending() -> int; watch(app) (once).
§7 TESTS
    tests/core/test_theme_sheet.py; the GUI tests of the theme.
§8' ROBUSTNESS / ERRORS
    Rules are split at '}' — the sheets of the program have no braces inside values or comments.
"""

PROPERTY = 'azimuthDark'
_STATE = {'dark': None, 'watched': False}
_PENDING = []  # the hidden widgets whose new look waits (mark(defer=True), 0.375.3)
_TASKS = []  # other work of a change of theme for hidden widgets (later(fn)): done with them
CHUNK = 25  # widgets repolished at one turn of the event loop (≈1 ms each on the Mac: 200 stopped the window 0.2 s)
LATER_MS = 1050  # the first turn: after the wipe of the theme (hub/theme_wipe.WIPE_MS 950), whose frames it would cut


def rules(text):
    out = []
    for chunk in text.split('}'):
        if '{' not in chunk:
            continue
        selectors, body = chunk.split('{', 1)
        selectors = selectors.strip()
        if selectors:
            out.append((selectors, body.strip()))
    return out


def self_form(selector):
    """The attribute put into a selector of one compound before its pseudo-states and subcontrols."""
    depth = 0
    for i, ch in enumerate(selector):
        if ch == '[':
            depth += 1
        elif ch == ']':
            depth -= 1
        elif ch == ':' and depth == 0:
            return selector[:i] + f'[{PROPERTY}="true"]' + selector[i:]
    return selector + f'[{PROPERTY}="true"]'


def both(light, dark):
    parts = [light]
    for selectors, body in rules(dark):
        forms = []
        for s in (x.strip() for x in selectors.split(',')):
            forms.append(f'*[{PROPERTY}="true"] {s}')
            if ' ' not in s and '>' not in s:
                forms.append(self_form(s))
        parts.append(', '.join(forms) + ' {' + body + '}')
    return '\n'.join(parts) + '\n'


def _repolish(widgets):
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QTabBar, QWidget

    style = None
    bars = []
    for w in widgets:
        try:
            style = style or w.style()
            style.unpolish(w)
            style.polish(w)
            QWidget.update(w)  # item views overload update(index)
            if isinstance(w, QTabBar):
                bars.append(w)
        except RuntimeError:  # deleted meanwhile
            pass
    # a bar of tabs keeps the sizes of its tabs and does not count them again after polish — it stayed narrower than its
    # tabs, the last name cut and the scroll buttons shown. QApplication.setStyleSheet sends this event to every widget;
    # here only to the bars.
    for bar in bars:
        try:
            QCoreApplication.sendEvent(bar, QEvent(QEvent.Type.StyleChange))
            bar.updateGeometry()
        except RuntimeError:
            pass


def mark(app, dark, defer=False):
    """The property on every window (top-level widget) whose value differs, and off on every widget that is no longer a
    window: the window of the sections is made on its own and then put into the hub (HubWindow) — marked dark at its
    start, it kept the mark inside the hub, and its pages stayed dark in the light theme. defer (0.375.3, the owner:
    «Смена темы немного подлагивает»): only the widgets shown now are repolished at once (≈ a third of the ≈3200 —
    the whole took ≈0.7 s before the wipe could start); the hidden ones (the other sections, the windows not shown)
    wait in _PENDING and are repolished CHUNK at a time after LATER_MS, or at once by flush() — a section or a window
    shown before that (hub show_section, watch)."""
    from PySide6.QtWidgets import QWidget

    _STATE['dark'] = bool(dark)
    changed = []
    for widget in app.allWidgets():
        try:
            want = bool(dark) if widget.isWindow() else False
            if bool(widget.property(PROPERTY)) != want:
                widget.setProperty(PROPERTY, want)
                changed.append(widget.window())
        except RuntimeError:
            pass
    if changed:
        tops = list(dict.fromkeys(changed))
        widgets = []
        for top in tops:
            widgets.append(top)
            widgets.extend(top.findChildren(QWidget))
        if defer:
            shown = []
            for w in widgets:
                try:
                    (shown if w.isVisible() else _PENDING).append(w)
                except RuntimeError:
                    pass
            widgets = shown
            _later()
        else:
            flush()
        _repolish(widgets)
    return len(changed)


def later(task):
    """task() done with the hidden widgets (after the wipe, or at flush) — the combo boxes not shown (app_theme)."""
    _TASKS.append(task)
    _later()


def _tasks():
    while _TASKS:
        task = _TASKS.pop(0)
        try:
            task()
        except RuntimeError:  # a widget deleted meanwhile
            pass


def _later():
    from PySide6.QtCore import QTimer

    if (_PENDING or _TASKS) and not _STATE.get('draining'):
        _STATE['draining'] = True
        QTimer.singleShot(LATER_MS, _drain)


def _drain():
    from PySide6.QtCore import QTimer

    part = _PENDING[:CHUNK]
    del _PENDING[:CHUNK]
    _repolish(part)
    if _PENDING:
        QTimer.singleShot(4, _drain)  # the events of the user between the parts
    else:
        _tasks()
        _STATE['draining'] = False


def flush():
    """Every widget still waiting repolished now (before a hidden section or window is shown)."""
    if _PENDING:
        part = list(dict.fromkeys(_PENDING))
        _PENDING.clear()
        _repolish(part)
    _tasks()
    return None


def pending():
    return len(_PENDING)


def watch(app):
    """Windows shown after a switch (a dialog without a parent) get the property when they take the focus."""
    if _STATE['watched']:
        return
    _STATE['watched'] = True

    def follow(*_):
        if _STATE['dark'] is not None:
            from PySide6.QtWidgets import QApplication

            instance = QApplication.instance()
            if instance is not None:
                flush()  # a window shown: nothing of it waits
                mark(instance, _STATE['dark'])

    app.focusWindowChanged.connect(follow)
