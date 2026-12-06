"""Render README screenshots of the real UI with demo data.

The script uses Qt's offscreen platform, a temporary settings file and stubbed
background workers, so it never touches the registry, process priorities or the
user's portable settings.  Run from the project root:

    .venv\\Scripts\\python.exe tools\\capture_screenshots.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "windows")
os.environ.setdefault("QT_SCALE_FACTOR", "1")
os.environ.setdefault("PCGO_SKIP_ELEVATION", "1")
os.environ.setdefault("PYTHONUTF8", "1")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import app.config as app_config  # noqa: E402
from app.config import Settings  # noqa: E402
from app.constants import GAME_BY_KEY  # noqa: E402
from app.core.cache_cleaner import CacheScanItem, CacheScanReport  # noqa: E402
from app.core.network_tweaks import NetworkInterface, NetworkScan  # noqa: E402
from app.core.process_optimizer import AffinityInfo  # noqa: E402
from app.models import GameSessionReport, ProcessInfo  # noqa: E402
from app.ui.theme import apply_theme  # noqa: E402

OUT = ROOT / "docs" / "screenshots"
TEMP_SETTINGS = Path(tempfile.gettempdir()) / "pcgo_screenshot_settings.json"
TEMP_SETTINGS.unlink(missing_ok=True)
app_config.SETTINGS_FILE = TEMP_SETTINGS

from app.ui.main_window import MainWindow  # noqa: E402


# Keep the screenshot run completely passive.
MainWindow._is_admin = lambda self: True  # type: ignore[method-assign]
MainWindow.detect_games = lambda self: None  # type: ignore[method-assign]
MainWindow.refresh_restore_info = lambda self: None  # type: ignore[method-assign]
MainWindow._start_monitoring = lambda self: None  # type: ignore[method-assign]
MainWindow._build_tray = lambda self: None  # type: ignore[method-assign]


def _wait(ms: int = 120) -> None:
    QTest.qWait(ms)


def _fill_home(window: MainWindow) -> None:
    home = window.home_page
    home.update_metrics(
        {
            "cpu": 24.0,
            "ram": 46.0,
            "ram_used": 7.4 * 1024**3,
            "ram_total": 16.0 * 1024**3,
            "frequency": 4300,
            "cores_logical": 12,
            "cores_physical": 6,
        }
    )
    home.update_gpu({"gpu": 38.0, "gpu_name": "NVIDIA GeForce RTX 3060"})
    # Skip the gauges' entry animation so the static screenshot is exact.
    for card, value in ((home.cpu_card, 24.0), (home.ram_card, 46.0), (home.gpu_card, 38.0)):
        if card.gauge._animation is not None:
            card.gauge._animation.stop()
        card.gauge.set_metric(value, animate=False)
    installs = {
        "cs2": SimpleNamespace(installed=True, message="Steam"),
        "fortnite": SimpleNamespace(installed=True, message="Epic Games"),
        "dota2": SimpleNamespace(installed=True, message="Steam"),
    }
    home.set_game_states(installs, {"cs2"})
    home.log_view.clear()
    for message, level in (
        ("Игра обнаружена: Counter-Strike 2 · PID 12844 · ожидание подтверждения.", "accent"),
        ("Оптимизация подтверждена: High priority, физические ядра, Standby List +1840 МБ.", "success"),
        ("Фон: Chrome, Discord, Telegram → Below Normal. OBS, Steam и античиты не затронуты.", "info"),
        ("Сеть: TcpAckFrequency=1, TCPNoDelay=1, NetworkThrottling отключён.", "success"),
    ):
        home.append_log(message, level)


def _fill_processes(window: MainWindow) -> None:
    page = window.processes_page
    spec = GAME_BY_KEY["cs2"]
    page.set_affinity_info(
        AffinityInfo(
            logical_cores=12,
            physical_cores=6,
            affinity=[0, 2, 4, 6, 8, 10],
            note="По одному потоку на физическое ядро (SMT/HT исключены).",
        )
    )
    page.set_running_game("cs2", 12844, spec)
    page.set_report(
        GameSessionReport(
            game_key="cs2",
            pid=12844,
            priority_ok=True,
            affinity_ok=True,
            affinity=[0, 2, 4, 6, 8, 10],
            physical_cores=6,
            logical_cores=12,
            standby_freed_mb=1840.0,
            background_lowered=["chrome.exe", "discord.exe", "telegram.exe"],
            power_throttling_disabled=True,
        ),
        spec,
    )
    page.update_processes(
        [
            ProcessInfo(12844, "cs2.exe", r"D:\Games\CS2\cs2.exe", 31.4, 2860, "High", True, "cs2"),
            ProcessInfo(15320, "escapefromtarkov.exe", r"D:\Games\EFT\EscapeFromTarkov.exe", 18.7, 5240, "High", True, "manual"),
            ProcessInfo(16608, "dota2.exe", r"D:\Games\Dota 2\game\bin\win64\dota2.exe", 9.2, 2140, "High", True, "dota2"),
        ]
    )
    page.log_view.clear()
    for message, level in (
        ("Обнаружена игра: Counter-Strike 2 (PID 12844). Ожидаю подтверждение…", "accent"),
        ("Приоритет: Normal → High. Affinity: физические ядра CPU 0,2,4,6,8,10.", "success"),
        ("Standby List очищен: освобождено 1840 МБ.", "success"),
        ("Фоновые приложения: Chrome, Discord, Telegram → Below Normal.", "info"),
        ("Приоритеты фона будут восстановлены после выхода из игры.", "info"),
    ):
        page.append_log(message, level)


def _fill_network(window: MainWindow) -> None:
    page = window.network_page
    page.set_options(
        {
            "tcp_ack_frequency": True,
            "tcp_nodelay": True,
            "tcp_del_ack_ticks": False,
            "disable_throttling": True,
        }
    )
    scan = NetworkScan(
        interfaces=[
            NetworkInterface(
                "{A1B2C3D4-1111-2222-3333-444455556666}",
                "Realtek Gaming 2.5GbE Family Controller",
                "192.168.1.42",
                True,
                1,
                1,
                None,
            ),
            NetworkInterface(
                "{A1B2C3D4-7777-8888-9999-AAAABBBBCCCC}",
                "Intel(R) Wi-Fi 6 AX201 160MHz",
                "192.168.1.77",
                True,
                1,
                1,
                0,
            ),
            NetworkInterface(
                "{A1B2C3D4-DDDD-EEEE-FFFF-000011112222}",
                "Hyper-V Virtual Ethernet Adapter",
                "169.254.10.5",
                False,
                None,
                None,
                None,
            ),
        ],
        network_throttling_index=0xFFFFFFFF,
        system_responsiveness=20,
    )
    page.set_scan(scan)
    page.log_view.clear()
    page.append_log("Сканирование завершено: 2 активных IPv4-интерфейса.", "success")
    page.append_log("Nagle отключён, NetworkThrottlingIndex = 0xFFFFFFFF.", "success")


def _fill_cache(window: MainWindow) -> None:
    page = window.cache_page
    items = [
        CacheScanItem(
            "temp",
            "Временные файлы Windows",
            "Пользовательский и системный Temp: только временные файлы.",
            "generic",
            1_640_000_000,
            4210,
            [Path(r"C:\Users\Public\AppData\Local\Temp")],
            True,
            details=["Кэш установщиков", "Временные файлы приложений"],
        ),
        CacheScanItem(
            "browser",
            "Кэш браузеров",
            "Chrome, Edge и Firefox: Cache и Code Cache, без паролей и закладок.",
            "generic",
            1_120_000_000,
            12840,
            [Path(r"C:\Users\Public\AppData\Local\Google\Chrome\User Data")],
            True,
        ),
        CacheScanItem(
            "shader",
            "Кэш шейдеров игр",
            "DirectX, NVIDIA, AMD и Steam shader cache.",
            "shader",
            2_840_000_000,
            3920,
            [Path(r"C:\Users\Public\AppData\Local\D3DSCache")],
            True,
        ),
        CacheScanItem(
            "recycle",
            "Корзина",
            "Содержимое корзины всех локальных дисков.",
            "generic",
            356_000_000,
            210,
            [Path(r"C:\$Recycle.Bin")],
            True,
        ),
        CacheScanItem(
            "wer",
            "Отчёты об ошибках",
            "Windows Error Reporting: старые дампы и отчёты.",
            "generic",
            48_000_000,
            32,
            [Path(r"C:\ProgramData\Microsoft\Windows\WER")],
            True,
        ),
    ]
    report = CacheScanReport(
        items=items,
        total_size=sum(item.size for item in items),
        total_files=sum(item.files for item in items),
    )
    page.set_scan(report)
    page.log_view.clear()
    page.append_log("Сканирование завершено: найдено 6,0 ГБ безопасного кэша.", "success")
    page.append_log("Игры, сохранения, конфиги и Документы не затрагиваются.", "info")


def _fill_settings(window: MainWindow) -> None:
    page = window.settings_page
    demo = Settings(
        minimize_to_tray=True,
        start_minimized=True,
        auto_optimize=True,
        lower_background=True,
        notifications=True,
        custom_games=[
            {
                "key": "manual:deltaforceclient-win64-shipping.exe:1a2b3c4d",
                "title": "Delta Force",
                "process": "deltaforceclient-win64-shipping.exe",
                "path": r"D:\Games\Delta Force\DeltaForceClient-Win64-Shipping.exe",
            },
            {
                "key": "manual:discovery.exe:5e6f7a8b",
                "title": "The Finals",
                "process": "discovery.exe",
                "path": r"D:\Games\The Finals\Discovery.exe",
            },
            {
                "key": "manual:readytorun-win64-shipping.exe:9c0d1e2f",
                "title": "Ready or Not",
                "process": "readytorun-win64-shipping.exe",
                "path": r"D:\Games\ReadyOrNot\ReadyOrNot-Win64-Shipping.exe",
            },
        ],
    )
    page.set_settings(demo, autostart_enabled=False, backup_count=3)
    page.set_restore_label(
        "Точка восстановления: включена · последняя создана 07.12.2026 в 00:28"
    )
    page.log_view.clear()
    for message, level in (
        ("Настройки сохранены: понижение фона включено.", "success"),
        ("Своя игра добавлена: Delta Force · deltaforceclient-win64-shipping.exe.", "accent"),
        ("Все изменения реестра сохраняются в backups\\snapshot_*.json.", "info"),
    ):
        page.append_log(message, level)


def _capture(window: MainWindow, name: str) -> None:
    _wait()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / name
    pixmap = window.grab()
    if not pixmap.save(str(path), "PNG"):
        raise RuntimeError(f"Could not save {path}")
    print(f"saved {path.relative_to(ROOT)} · {pixmap.width()}x{pixmap.height()}")


def main() -> int:
    app = QApplication(sys.argv)
    apply_theme(app)
    window = MainWindow()
    window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    window.resize(1180, 1240)
    window.show()
    _wait(180)

    _fill_home(window)
    window.switch_page(0, animate=False)
    window.home_page.scroll.verticalScrollBar().setValue(0)
    _capture(window, "home.png")

    window.resize(1180, 1000)
    _wait()
    _fill_processes(window)
    window.switch_page(1, animate=False)
    window.processes_page.scroll.verticalScrollBar().setValue(0)
    _capture(window, "processes.png")

    _fill_network(window)
    window._network_scanned = True  # type: ignore[attr-defined]
    window.switch_page(2, animate=False)
    window.network_page.scroll.verticalScrollBar().setValue(0)
    _capture(window, "network.png")

    _fill_cache(window)
    window.switch_page(3, animate=False)
    window.cache_page.scroll.verticalScrollBar().setValue(0)
    _capture(window, "cache.png")

    _fill_settings(window)
    window.resize(1180, 940)
    _wait()
    window.switch_page(4, animate=False)
    window.settings_page.scroll.verticalScrollBar().setValue(0)
    _capture(window, "settings.png")

    window.resize(1180, 1120)
    _wait()
    window.settings_page.scroll.ensureWidgetVisible(
        window.settings_page.custom_list, 40, 40
    )
    _wait()
    scrollbar = window.settings_page.scroll.verticalScrollBar()
    scrollbar.setValue(scrollbar.value() + 110)
    _capture(window, "settings-custom-games.png")

    window._force_quit = True
    window.close()
    app.quit()
    TEMP_SETTINGS.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
