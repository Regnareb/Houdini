"""Preference dialogs for the Regnareb Houdini tools.

FirstLaunch  Shown once, and again whenever VERSION is bumped, to apply recommended
             Houdini settings, install optional packages and assign hotkeys.
Preferences  The regular preferences window.
"""
from __future__ import annotations

import enum
import logging
import functools
from dataclasses import dataclass
from typing import Callable

from PySide6 import QtCore, QtWidgets

import hou
import hdefereval
import lib.houqt as qt
import tools.installer
from common import events, hou_utils, sceneviewer

logger = logging.getLogger(__name__)

# History: 1 = base Houdini settings, defaults and hotkeys
#          2 = qLib / aeLib installers
#          3 = "Paste and Connect to Selected" hotkey
#               Paste image in network pane

VERSION = 3
PREF_PREFIX = 'custom.regnareb.'


# Preference helpers
def set_preference(name: str, value: str) -> bool:
    """Set a preference, creating it first if it does not exist yet.
    (hou.setPreference silently fails for custom preferences that were never added.)"""
    if not hou.setPreference(name, value):
        return hou.addPreference(name, value)
    return True


def get_custom_pref(name: str, default: str = '') -> str:
    return hou.getPreference(PREF_PREFIX + name) or default


def set_custom_pref(name: str, value: str) -> bool:
    return set_preference(PREF_PREFIX + name, value)


def bool_to_pref(state: bool) -> str:
    return '1' if state else '0'


class PrefState(enum.Enum):
    NOT_INITIALISED = enum.auto()  # Houdini has not written its basic prefs yet (very first launch)
    UP_TO_DATE = enum.auto()
    OUTDATED = enum.auto()         # There are options this user has never been offered


def installed_version() -> int:
    return int(get_custom_pref('installedversion') or 0)


def get_pref_state() -> PrefState:
    """Houdini needs several launches to get initialised correctly.
    The pref 'networkeditor.shownodeshapes' is empty the very first time Houdini is launched,
    and lots of settings can't be set yet, which is why we delay the display of the UI."""
    if hou.getPreference('networkeditor.shownodeshapes') == '':
        return PrefState.NOT_INITIALISED
    if installed_version() < VERSION:
        return PrefState.OUTDATED
    return PrefState.UP_TO_DATE


# Houdini version differences
def desktop_names() -> list[str]:
    if hou_utils.get_houdini_version() >= 22:
        return hou.ui.desktopNames()
    return [desktop.name() for desktop in hou.ui.desktops()]


def viewport_schemes() -> list[str]:
    schemes = ['Light', 'Dark', 'Grey']
    if hou_utils.get_houdini_version() >= 22:
        schemes.append('DarkGrey')
    return schemes


# Small Qt helpers
def select_text(combobox: QtWidgets.QComboBox, text: str) -> None:
    """Select an item by its text, leaving the current item alone if it does not exist."""
    index = combobox.findText(text)
    if index >= 0:
        combobox.setCurrentIndex(index)


def rgba_css(color) -> str:
    return 'background-color: rgba({}); border: none;'.format(', '.join(str(i) for i in color))


# FirstLaunch data: everything the dialog offers, tagged with the VERSION that introduced it
@dataclass(frozen=True)
class HoudiniSetting:
    """A built-in Houdini preference shown as a checkbox. `value` is applied when it is checked."""
    pref: str
    label: str
    value: str
    tooltip: str
    since: int = 1


@dataclass(frozen=True)
class Package:
    name: str
    url: str
    installer: Callable[[], object]
    is_installed: Callable[[], bool]
    tooltip: str
    since: int = 2


@dataclass(frozen=True)
class Shortcut:
    label: str
    default: str
    command: str
    description: str = ''  # Tool description
    remove_command: str = ''  # Existing binding to free up if the user keeps our default key
    since: int = 1


HOUDINI_SETTINGS = (
    HoudiniSetting('networkeditor.shownodeshapes', 'Disable Nodes Shapes', '0',
                   'Use only rectangular node shapes in the network editor.\n'
                   'This may speed up the display of extremely complex networks.'),
    HoudiniSetting('networkeditor.showsimpleshape', 'Use Simple Node Shapes', '1',
                   'You can turn off display of custom node shapes in the network editor\n'
                   'This may speed up the display of extremely complex networks.'),
    HoudiniSetting('networkeditor.doautomovenodes', 'Disable Auto Move Nodes', '0',
                   "Won't auto move nodes when connecting a node in between other nodes that are too close"),
    HoudiniSetting('networkeditor.showanimations', 'Disable Nodes Animations', '0',
                   'Disable animations with certain changes and transitions in the network editor '
                   '(for example, moving nodes out the way when a new node is placed).'),
    HoudiniSetting('networkeditor.maxflyoutscale', 'Set Low Size to Show Ring', '5',
                   'Set the node ring around nodes apparition to the lowest setting.'),
    HoudiniSetting('tools.createincontext.val', 'Create Tools In Context', '1',
                   'Shelf tools will be created inside the selected node\nInstead of at the obj level.'),
    HoudiniSetting('tools.sopviewmode.val', 'Show Displayed Node instead of Selected node', '0',
                   'The node displayed in the viewport will be the one with the display flag enabled '
                   'instead of the selected node.'),
    # Note: 'general.ui.icon_size' and 'general.ui.scale' can't be changed through hou.setPreference.
    HoudiniSetting('general.uiplaybar.menu', 'Set UI to Compact Mode', '1',
                   'Change the playbar and UI icon size to compact.'),
)

PACKAGES = (
    Package('qLib', 'https://qlab.github.io/qLib/',
            tools.installer.QLibPackageInstaller, hou_utils.is_qlib_installed,
            'Install the package qlib.'),
    Package('aeLib', 'https://github.com/Aeoll/Aelib',
            tools.installer.AELibPackageInstaller, hou_utils.is_aelib_installed,
            'Install the package aelib.'),
)

SHORTCUTS = (
    Shortcut('Copy Parameter', 'Ctrl+Shift+C', 'h.pane.parms.copy_parm'),
    Shortcut('Paste Parameter Reference', 'Ctrl+Shift+V', 'h.pane.parms.paste_refs'),
    Shortcut('Paste Object Merge', 'Alt+V', 'h.pane.wsheet.tool:br_paste_object_merge',
             'Create an Object Merge linked to the node in clipboard', remove_command='h.paste'),
    Shortcut('Cycle Display Flag', 'R', 'h.tool:br_cycle_display_flag',
             'Cycle display flag between all selected nodes', remove_command='h.pane.wsheet.flag3_mode'),
    Shortcut('Display Next Output', 'Alt+X', 'h.pane.wsheet.tool:br_display_next_output',
             'Show the selected node next Output', remove_command='h.cut'),
    Shortcut('Toggle Dependency Links', 'Ctrl+D', 'h.pane.wsheet.tool:br_toggle_dependancy_links',
             'Disable/enable dependency links'),
    Shortcut('Connect Selected Nodes', 'Shift+Y', 'h.pane.wsheet.tool:br_connect_selected_nodes',
             'Connect all selected node in order of height'),
    Shortcut('Scrub Timeline', 'K', 'h.pane.gview.tool:br_scrub_timeline',
             'Move the current frame while clicking in the viewport'),
    Shortcut('Switch All Viewports Background', 'Alt+B', 'h.pane.gview.tool:br_ui_viewports_colour',
             'Change colors scheme of all viewports', remove_command='h.pane.edit_bookmark'),
    Shortcut('Switch Current Viewport Background', 'Ctrl+Alt+B', 'h.pane.gview.tool:br_ui_viewport_colour',
             'Change colors scheme of the current viewport'),
    Shortcut('Change Particles Display', 'Shift+D', 'h.pane.gview.tool:br_change_particles_display',
             'Cycle between particle types of display'),
    Shortcut('Toggle Cooking Mode', 'F10', 'h.tool:br_toggle_update_mode',
             'Cycle between manual and cooking mode'),
    Shortcut('Reset Viewport', 'F12', 'h.reset_viewport', 'Reset and reload the viewport'),
    Shortcut('Create Node Preview', 'M', 'h.pane.wsheet.tool:br_create_node_preview',
             'Create preview for selected nodes'),
    Shortcut('Paste and Connect to Selected Nodes', 'Alt+Shift+V',
             'h.pane.wsheet.tool:br_paste_and_connect_to_selected',
             'Paste all nodes in clipboard to each selected nodes and connect to the top pasted node',
             since=3),
)

# Custom preferences written when the dialog is accepted, keyed by the VERSION that introduced them.
DEFAULT_PREFS_BY_VERSION = {
    1: {
        'scrub_timeline_mode': 'Relative',
        'scrub_timeline_keep_pressed': '1',
        'preview_resolutionX': '640',
        'preview_resolutionY': '640',
        'preview_widthratio': '1',
        'on_open_go_manual': '1',
        'transfer_display_node': '1',
        'paste_images_to_network': '1',
        'create_null_alt_click': '1',
        'drag_and_drop': '1',
        'drag_and_drop_in_context': '1',
    },
    2: {
        'add_animated_badge': '0',
    },
    2: {
        'paste_images_to_network': '1',
    },
}
PREF_DEFAULTS = {name: value for prefs in DEFAULT_PREFS_BY_VERSION.values() for name, value in prefs.items()}



class FirstLaunch(QtWidgets.QDialog):
    """Modal dialog offering the options the user has not seen yet.
    With force=True it offers everything again, whatever was installed before.
    Use show_firstlaunch() rather than instantiating it directly."""

    def __init__(self, force: bool = False):
        super().__init__(hou.ui.mainQtWindow())
        self.force = force
        self.installed = installed_version()
        self.setWindowTitle('Reset Preferences?' if force else 'New Preferences')
        self.setModal(True)

        self.package_inputs = []    # [(Package, QCheckBox)]
        self.setting_inputs = []    # [(HoudiniSetting, QCheckBox)]
        self.shortcut_inputs = []   # [(Shortcut, KeySequenceRecorder)]
        self.desktop_checkbox = None
        self.desktop_combobox = None
        self.shortcuts_groupbox = None

        self.row_layout = QtWidgets.QVBoxLayout(self)
        self._build_packages()
        self._build_settings()
        self._build_shortcuts()
        self._build_buttons()

    def _is_new(self, version: int) -> bool:
        """True if something introduced in `version` has not been offered to this user yet."""
        return self.force or self.installed < version

    # ---- building the UI ---------------------------------------------------
    def _build_packages(self):
        for package in PACKAGES:
            if not self._is_new(package.since):
                continue
            installed = package.is_installed()
            label = f'Install {package.name}' + (' (already installed)' if installed else '')
            row = qt.RowLayout()
            checkbox = row.addCheckbox(label, False)
            checkbox.setEnabled(not installed)
            checkbox.setStyleSheet('font-weight: bold')
            link = row.addLabel(f'<a style="text-decoration: none" href="{package.url}">Website</a>')
            link.setOpenExternalLinks(True)
            link.setAlignment(QtCore.Qt.AlignRight)
            row.setToolTip(package.tooltip)
            self.row_layout.addLayout(row)
            self.package_inputs.append((package, checkbox))

    def _build_settings(self):
        for setting in HOUDINI_SETTINGS:
            if not self._is_new(setting.since):
                continue
            row = qt.RowLayout()
            checkbox = row.addCheckbox(setting.label, True)
            if setting.tooltip:
                row.setToolTip(setting.tooltip)
            self.row_layout.addLayout(row)
            self.setting_inputs.append((setting, checkbox))

        if self._is_new(1):
            row = qt.RowLayout()
            self.desktop_checkbox = row.addCheckbox('Start In Desktop', True)
            self.desktop_combobox = row.addCombobox(desktop_names())
            select_text(self.desktop_combobox, 'Compact')
            self.desktop_checkbox.toggled.connect(row.connectCheckboxState)
            row.setToolTip('Always force this Desktop when launching Houdini or opening a new scene.')
            self.row_layout.addLayout(row)

    def _build_shortcuts(self):
        shortcuts = [s for s in SHORTCUTS if self._is_new(s.since)]
        if not shortcuts:
            return
        self.shortcuts_groupbox = QtWidgets.QGroupBox('Set Shortcuts')
        self.shortcuts_groupbox.setCheckable(True)
        self.shortcuts_groupbox.setToolTip('Set shortcut to "Escape" to not set a shortcut.')
        layout = QtWidgets.QVBoxLayout(self.shortcuts_groupbox)
        for shortcut in shortcuts:
            row = qt.RowLayout()
            row.addLabel(shortcut.label)
            row.addSpacer()
            recorder = qt.KeySequenceRecorder(shortcut.default)
            row.addWidget(recorder)
            layout.addLayout(row)
            self.shortcut_inputs.append((shortcut, recorder))
        self.row_layout.addWidget(self.shortcuts_groupbox)

    def _build_buttons(self):
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.save_prefs)
        buttons.rejected.connect(self.reject)
        self.row_layout.addStretch()
        self.row_layout.addWidget(buttons)

    # ---- saving --------------------------------------------------------------
    def save_prefs(self):
        self._save_default_prefs()
        self._save_settings()
        self._install_packages()
        self._save_shortcuts()
        # Remember what the user has been offered, so this window only shows again when new options exist
        set_custom_pref('installedversion', str(VERSION))
        self.accept()

    def _save_default_prefs(self):
        for version, prefs in DEFAULT_PREFS_BY_VERSION.items():
            if self._is_new(version):
                for name, value in prefs.items():
                    set_custom_pref(name, value)

    def _save_settings(self):
        for setting, checkbox in self.setting_inputs:
            if checkbox.isChecked() and not hou.setPreference(setting.pref, setting.value):
                logger.warning("Couldn't set the Houdini preference %s", setting.pref)

        if self.desktop_checkbox is not None:
            change_desktop = self.desktop_checkbox.isChecked()
            set_custom_pref('on_open_change_desktop', bool_to_pref(change_desktop))
            if change_desktop:
                hou.setPreference('general.desk.val', self.desktop_combobox.currentText())

    def _install_packages(self):
        for package, checkbox in self.package_inputs:
            if checkbox.isChecked():
                hdefereval.executeDeferred(package.installer().install)

    def _save_shortcuts(self):
        if self.shortcuts_groupbox is None or not self.shortcuts_groupbox.isChecked():
            return
        for shortcut, recorder in self.shortcut_inputs:
            key = recorder.displayText()
            if not key:  # The user cleared it (Escape): do nothing
                continue
            if shortcut.remove_command and key.lower() == shortcut.default.lower():
                hou.hotkeys.removeAssignment(shortcut.remove_command, key)
            if ':' in shortcut.command:  # Custom tools have to be registered before they can be assigned
                hou.hotkeys.addCommand(shortcut.command, f'{shortcut.label} - BR', shortcut.description)
            hou.hotkeys.addAssignment(shortcut.command, key)
        if not hou.hotkeys.saveOverrides():
            logger.error("Couldn't save hotkey override file.")


# Preferences dialog
@dataclass(frozen=True)
class Toggle:
    """A custom checkbox preference stored as '1' / '0' under PREF_PREFIX + key."""
    key: str
    label: str
    tooltip: str


SCENE_OPEN_TOGGLES = (
    Toggle('on_open_go_manual',
           'Set cooking to Manual',
           'When opening a scene, the cooking will be set to Manual to prevent the loading of a heavy scene.'),
)

NETWORK_TOGGLES = (
    Toggle('transfer_display_node',
           'Transfer Display Flag on child connection',
           "When connecting a child node to a Displayed one, the connected node will inherit the Display flag unless the child is on the ignore list (in case it's a heavy node)"),
    Toggle('create_null_alt_click',
           'Create a NULL when Alt+click with a node selected',
           'If you have a node selected in the network view and Alt+click on an empty area, it will create a NULL node connected to that selected node.'),
    Toggle('add_animated_badge',
           'Add a badge to animated nodes (experimental)',
           'Add a badge that shows if a node is animated (green), one of its children is (orange) or if both are (green and orange).'),
    Toggle('drag_and_drop',
           'Enable Drag And Drop of files from File Explorer',
           'When activated you can drop images/txt (font)/abc/usd/obj/fbx/mdd/ass (Arnold)/rs (Redshift) directly in the Network Editor.\nPress Ctrl to merge a .hip in the current file. Or create a background image if Ctrl/Shift/Alt'),
    Toggle('drag_and_drop_in_context',
           'Drag and dropped files create nodes in the current context',
           'If this is checked, drag and dropping a file in Houdini will always create the nodes in the current context.\nOtherwise it use the roots "/obj /ch /stage /out /shop /tasks /mat"'),
    Toggle('paste_images_to_network',
           'Paste images from clipboard to insert as background image',
           'If this is checked, pressing Ctrl+C on an image in the explorer then Ctrl+V in a Network Pane\nwill create a background image directly in the network. Images stored in "$HIP"'),
)

VIEWPORT_TOGGLES = (
    Toggle('scrub_timeline_keep_pressed',
           'Scrub Timeline tool shortcut needs to be kept pressed',
           'You need to keep the shortcut pressed then click on the viewport to change the current time like in Maya.\nOtherwise it is used as a classic shortcut.'),
)


class Preferences(QtWidgets.QDialog):
    """The regular preferences window. Use show_prefs() rather than instantiating it directly."""

    def __init__(self):
        super().__init__(hou.ui.mainQtWindow())
        self.setWindowTitle('Regnareb Preferences')
        self.checkboxes = {}  # pref name (without prefix) -> QCheckBox

        scene_rows = {'on_open_change_desktop': self._build_desktop_row()}
        scene_rows.update(self._toggle_rows(SCENE_OPEN_TOGGLES))

        network_rows = self._toggle_rows(NETWORK_TOGGLES)
        network_rows['nodepreview_resolution'] = self._build_preview_resolution_row()
        network_rows['nodepreview_widthratio'] = self._build_preview_ratio_row()

        viewport_rows = self._toggle_rows(VIEWPORT_TOGGLES)
        viewport_rows['scrub_timeline_mode'] = self._build_scrub_mode_row()
        viewport_rows['viewport_colors'] = self._build_viewport_colors_row()

        buttons = qt.RowLayout()
        buttons.addSpacer()
        for action in ('apply', 'accept', 'close'):
            button = buttons.addButton(action.capitalize())
            button.clicked.connect(functools.partial(self.on_button, action))

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(qt.GroupBox('On Scene Open', scene_rows, collapsible=False))
        layout.addWidget(qt.GroupBox('Network View', network_rows, collapsible=False))
        layout.addWidget(qt.GroupBox('Viewport View', viewport_rows, collapsible=False))
        layout.addStretch()
        layout.addLayout(buttons)
        self.setContentsMargins(0, 0, 0, 0)
        self.load_prefs()

    # ---- building the UI ---------------------------------------------------
    def _toggle_rows(self, toggles):
        rows = {}
        for toggle in toggles:
            row = qt.RowLayout()
            self.checkboxes[toggle.key] = row.addCheckbox(toggle.label)
            if toggle.tooltip:
                row.setToolTip(toggle.tooltip)
            rows[toggle.key] = row
        return rows

    def _build_desktop_row(self):
        row = qt.RowLayout()
        self.desktop_checkbox = row.addCheckbox('Apply Default Desktop')
        self.desktop_combobox = row.addCombobox(desktop_names())
        select_text(self.desktop_combobox, 'Compact')
        self.desktop_checkbox.toggled.connect(row.connectCheckboxState)
        self.desktop_row = row
        self.checkboxes['on_open_change_desktop'] = self.desktop_checkbox
        return row

    def _build_preview_resolution_row(self):
        row = qt.RowLayout()
        row.addLabel('Node Preview Resolution')
        self.preview_fields = [row.addField(maximum=1000), row.addField(maximum=1000)]
        return row

    def _build_preview_ratio_row(self):
        row = qt.RowLayout()
        row.addLabel('Node Preview Width Ratio')
        self.ratio_field = row.addField()
        return row

    def _build_scrub_mode_row(self):
        row = qt.RowLayout()
        row.addLabel('Scrub Timeline mode: ')
        row.addSpacer()
        self.scrub_mode_combobox = row.addCombobox(['Relative', 'Absolute'])
        row.setToolTip('Relative mode means the timeline moves with mouse movement.\n'
                       'Absolute mode means the horizontal axis of the viewport is the same as the timeline,\n'
                       'if you click on the left you are set to the beginning, on the right at the end.')
        return row

    def _build_viewport_colors_row(self):
        row = qt.RowLayout()
        row.addLabel('Viewport Colors')
        self.scheme_combobox = row.addCombobox(viewport_schemes())
        self.top_button = row.addButton('Top')
        self.bottom_button = row.addButton('Bot')
        self.scheme_combobox.currentIndexChanged.connect(self.on_scheme_changed)
        self.top_button.clicked.connect(functools.partial(self.choose_color, 'top'))
        self.bottom_button.clicked.connect(functools.partial(self.choose_color, 'bot'))
        row.setToolTip('Set your viewport color scheme and background colors.')
        return row

    def load_prefs(self):
        for key, checkbox in self.checkboxes.items():
            checkbox.setChecked(get_custom_pref(key, PREF_DEFAULTS.get(key, '1')) == '1')

        # Unlike the other checkboxes, an unset desktop preference means "off"
        self.desktop_checkbox.setChecked(get_custom_pref('on_open_change_desktop') == '1')
        select_text(self.desktop_combobox, hou.getPreference('general.desk.val'))
        self.desktop_row.connectCheckboxState()  # Sync the enabled state of the combobox

        select_text(self.scrub_mode_combobox, get_custom_pref('scrub_timeline_mode', 'Relative'))

        for field, name in zip(self.preview_fields, ('preview_resolutionX', 'preview_resolutionY')):
            field.setText(get_custom_pref(name, PREF_DEFAULTS[name]))
        self.ratio_field.setText(get_custom_pref('preview_widthratio', PREF_DEFAULTS['preview_widthratio']))
        self.load_viewport_colors()

    def load_viewport_colors(self, scheme=None):
        self.viewport_colors = sceneviewer.ViewportColor(scheme)
        qt.block_signals([self.scheme_combobox], True)  # Selecting the scheme here must not reload it
        select_text(self.scheme_combobox, self.viewport_colors.scheme.name())
        qt.block_signals([self.scheme_combobox], False)
        colors = self.viewport_colors.colors
        self.update_colors_ui(colors.get('BackgroundColor'), colors.get('BackgroundBottomColor'))

    def save_prefs(self):
        for key, checkbox in self.checkboxes.items():
            set_custom_pref(key, bool_to_pref(checkbox.isChecked()))

        if self.checkboxes['add_animated_badge'].isChecked():
            events.event_add_all_animated_badges()
        else:
            events.event_delete_all_animated_badges()

        if self.desktop_checkbox.isChecked():
            set_preference('general.desk.val', self.desktop_combobox.currentText())
        set_custom_pref('scrub_timeline_mode', self.scrub_mode_combobox.currentText())
        set_custom_pref('preview_resolutionX', self.preview_fields[0].text())
        set_custom_pref('preview_resolutionY', self.preview_fields[1].text())
        set_custom_pref('preview_widthratio', self.ratio_field.text())
        self.viewport_colors.save_colors()

    # ---- slots ---------------------------------------------------------------
    def on_button(self, action, *_):
        if action in ('accept', 'apply'):
            self.save_prefs()
            self.load_prefs()
        if action in ('accept', 'close'):
            self.close()

    def on_scheme_changed(self, *_):
        name = self.scheme_combobox.currentText()
        self.load_viewport_colors(getattr(hou.viewportColorScheme, name))

    def choose_color(self, which, *_):
        """`which` is 'top' or 'bot', matching the keyword arguments of ViewportColor.set_backgroundcolors."""
        color = QtWidgets.QColorDialog.getColor()
        if color.isValid():
            kwargs = {which: list(color.getRgb())}
            self.update_colors_ui(**kwargs)
            self.viewport_colors.set_backgroundcolors(**kwargs)

    def update_colors_ui(self, top=None, bot=None):
        for button, color in ((self.top_button, top), (self.bottom_button, bot)):
            color = self._resolve_color(color)
            if color:
                button.setStyleSheet(rgba_css(color))

    def _resolve_color(self, color):
        """Return a displayable colour, following '@Name' references. None means leave the button as is."""
        if not color or 'ALPHA' in color:
            return None
        if '@' in color:
            color = self.viewport_colors.colors[color.replace('@', '')]
        return color


def show_firstlaunch(force: bool = False):
    """Show the first launch dialog. Returns None when there is nothing new to offer."""
    if not force and get_pref_state() is not PrefState.OUTDATED:
        return None
    ui = FirstLaunch(force)
    ui.show()
    return ui


def show_prefs():
    """Show the preferences, or the first launch dialog if the user has options they never saw."""
    ui = show_firstlaunch()
    if get_pref_state() is PrefState.UP_TO_DATE:
        ui = Preferences()
        ui.show()
        return ui
    return ui