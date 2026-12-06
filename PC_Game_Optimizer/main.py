"""PC Game Optimizer entry point.

Run from D:\\PC_Game_Optimizer:
    python main.py

The app requests UAC elevation because process priorities, registry tweaks and
the Windows standby-list purge require administrator rights.
"""
from __future__ import annotations

import getpass
import os
import sys
import traceback

from PyQt6.QtWidgets import QApplication

from app import __version__
from app.constants import APP_ID, APP_NAME
from app.single_instance import SingleInstance
from app.ui.icons import app_icon
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme
from app.utils import (
    get_logger,
    is_admin,
    relaunch_as_admin,
    set_app_user_model_id,
    show_native_message,
)


def _exception_hook(exc_type, exc_value, exc_tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    get_logger().error("Unhandled exception:\n%s", text)
    try:
        show_native_message(
            APP_NAME,
            "Произошла непредвиденная ошибка. Подробности сохранены в logs/app.log.\n\n"
            f"{exc_value}",
            0x10,
        )
    except Exception:
        pass


def main() -> int:
    sys.excepthook = _exception_hook

    if (
        not is_admin()
        and "--no-elevate" not in sys.argv
        and os.environ.get("PCGO_SKIP_ELEVATION") != "1"
    ):
        if relaunch_as_admin():
            return 0
        show_native_message(
            APP_NAME,
            "Для работы с приоритетами процессов, реестром и Standby List нужны права администратора.\n"
            "Запуск отменён.",
            0x30,
        )
        return 1

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("FrameZero")
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())
    set_app_user_model_id(APP_ID)
    apply_theme(app)

    username = getpass.getuser().replace(" ", "_")
    single = SingleInstance(f"PC_Game_Optimizer_{username}", app)
    if single.already_running:
        single.notify_existing()
        return 0

    window = MainWindow()
    single.show_requested.connect(window.show_window)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
