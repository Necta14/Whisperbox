"""FluentWindow shell: navigation, theme and Mica handling."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
from qfluentwidgets import (
    FluentWindow, NavigationItemPosition, FluentIcon, setTheme, setThemeColor, Theme,
)

from app import __app_name__
from app.config import AppConfig
from app.i18n import t
from app.ui.pages.about_page import AboutPage
from app.ui.pages.models_page import ModelsPage
from app.ui.pages.settings_page import SettingsPage
from app.ui.pages.transcribe_page import TranscribePage
from app.ui.state import AppState
from app.utils import paths
from app.utils.logging_setup import get_logger

log = get_logger("window")

_THEME_MAP = {"System": Theme.AUTO, "Light": Theme.LIGHT, "Dark": Theme.DARK}


class MainWindow(FluentWindow):
    def __init__(self, config: AppConfig):
        super().__init__()
        self.config = config
        self.state = AppState(config)

        self.transcribe_page = TranscribePage(self.state)
        self.models_page = ModelsPage(self.state)
        self.settings_page = SettingsPage(self.state)
        self.about_page = AboutPage()

        self.addSubInterface(self.transcribe_page, FluentIcon.PLAY, t("nav.transcribe"))
        self.addSubInterface(self.models_page, FluentIcon.DOWNLOAD, t("nav.models"))
        self.addSubInterface(self.settings_page, FluentIcon.SETTING, t("nav.settings"),
                             position=NavigationItemPosition.BOTTOM)
        self.addSubInterface(self.about_page, FluentIcon.INFO, t("nav.about"),
                             position=NavigationItemPosition.BOTTOM)

        self._init_window()
        self.state.configChanged.connect(self._apply_appearance)
        self._apply_appearance()

    def _init_window(self) -> None:
        self.setWindowTitle(__app_name__)
        self.resize(1060, 780)
        self.setMinimumSize(900, 640)
        icon = paths.icon_file()
        if icon:
            self.setWindowIcon(QIcon(str(icon)))
        # centre on the primary screen
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(geo.center().x() - self.width() // 2,
                      geo.center().y() - self.height() // 2)

    def _apply_appearance(self) -> None:
        setTheme(_THEME_MAP.get(self.config.theme, Theme.AUTO))
        setThemeColor("#0a84ff")
        try:
            self.setMicaEffectEnabled(bool(self.config.mica_enabled))
        except Exception as exc:  # not on Windows 11 / unsupported
            log.debug("Mica not available: %s", exc)

    def closeEvent(self, event) -> None:
        # stop a running transcription cleanly
        worker = getattr(self.transcribe_page, "worker", None)
        if worker and worker.isRunning():
            worker.cancel()
            worker.wait(3000)
        self.config.save()
        super().closeEvent(event)
