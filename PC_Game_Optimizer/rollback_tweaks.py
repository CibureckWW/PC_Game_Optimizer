"""Standalone rollback tool for PC Game Optimizer.

This file intentionally uses only the Python standard library.  It can be run
even when the main GUI is broken or cannot start:

    python rollback_tweaks.py                 # interactive menu
    python rollback_tweaks.py --latest --yes  # newest snapshot
    python rollback_tweaks.py --all --yes     # all snapshots, newest first
    python rollback_tweaks.py --list

It restores registry values and service parameters from the JSON snapshots
created in D:\\PC_Game_Optimizer\\backups.
"""
from __future__ import annotations

import argparse
import base64
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

APP_TITLE = "PC Game Optimizer · Rollback Tool"
HIVES = {
    "HKEY_LOCAL_MACHINE": 0x80000002,
    "HKLM": 0x80000002,
    "HKEY_CURRENT_USER": 0x80000001,
    "HKCU": 0x80000001,
    "HKEY_CLASSES_ROOT": 0x80000000,
    "HKCR": 0x80000000,
    "HKEY_USERS": 0x80000003,
    "HKU": 0x80000003,
}
KEY_READ = 0x20019
KEY_SET_VALUE = 0x0002
KEY_WOW64_64KEY = 0x0100
ERROR_ALREADY_EXISTS = 183
ERROR_NOT_ALL_ASSIGNED = 1300

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent
BACKUP_DIR = BASE_DIR / "backups"
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "rollback.log"


def log(message: str) -> None:
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{stamp} | {message}"
    print(message)
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate_and_exit(args: list[str]) -> None:
    if getattr(sys, "frozen", False):
        executable = sys.executable
        params = subprocess.list2cmdline(args)
    else:
        executable = sys.executable
        params = subprocess.list2cmdline([str(Path(__file__).resolve()), *args])
    if "--pause" not in args:
        params += " --pause"
    result = ctypes.windll.shell32.ShellExecuteW(
        None, "runas", executable, params, str(BASE_DIR), 5
    )
    if result <= 32:
        log("Не удалось запросить права администратора. Запустите файл от имени администратора.")
    raise SystemExit(0 if result > 32 else 1)


# ---------------------------------------------------------------------------
# Registry helpers
# ---------------------------------------------------------------------------


def open_hive(name: str) -> int:
    return HIVES[name.upper()]


def key_exists(hive: int, key_path: str) -> bool:
    try:
        handle = ctypes.windll.advapi32.RegOpenKeyExW(
            hive, key_path, 0, KEY_READ | KEY_WOW64_64KEY, ctypes.byref(ctypes.c_void_p())
        )
        return handle == 0
    except Exception:
        return False


def _reg_open(hive: int, key_path: str, access: int):
    import winreg

    return winreg.OpenKey(hive, key_path, 0, access | KEY_WOW64_64KEY)


def decode_data(data: Any, value_type: int) -> Any:
    import winreg

    if isinstance(data, dict) and data.get("encoding") == "base64":
        return base64.b64decode(str(data.get("value", "")))
    if isinstance(data, list) and value_type == winreg.REG_MULTI_SZ:
        return tuple(str(item) for item in data)
    return data


def restore_registry_entry(entry: dict[str, Any], dry_run: bool = False) -> None:
    import winreg

    hive = open_hive(str(entry.get("hive", "HKEY_LOCAL_MACHINE")))
    key_path = str(entry.get("key", ""))
    name = str(entry.get("name", ""))
    exists = bool(entry.get("exists", False))
    key_existed = bool(entry.get("key_existed", True))
    value_type = int(entry.get("type", winreg.REG_SZ))
    data = decode_data(entry.get("data"), value_type)
    label = f"{entry.get('hive')}\\{key_path} :: {name or '(default)'}"

    if dry_run:
        log(f"  [dry-run] {'SET' if exists else 'DELETE'} {label}")
        return

    if exists:
        handle = winreg.CreateKeyEx(hive, key_path, 0, winreg.KEY_SET_VALUE | KEY_WOW64_64KEY)
        try:
            winreg.SetValueEx(handle, name, 0, value_type, data)
        finally:
            winreg.CloseKey(handle)
        log(f"  OK  SET    {label}")
    else:
        try:
            handle = winreg.OpenKey(hive, key_path, 0, winreg.KEY_SET_VALUE | KEY_WOW64_64KEY)
            try:
                winreg.DeleteValue(handle, name)
            finally:
                winreg.CloseKey(handle)
            log(f"  OK  DELETE {label}")
        except FileNotFoundError:
            log(f"  --  ABSENT {label}")
        if not key_existed:
            try:
                handle = winreg.OpenKey(hive, key_path, 0, KEY_READ | KEY_WOW64_64KEY)
                try:
                    count = winreg.QueryInfoKey(handle)[0]
                finally:
                    winreg.CloseKey(handle)
                if count == 0:
                    parent_path, _, leaf = key_path.rpartition("\\")
                    parent = winreg.OpenKey(
                        hive, parent_path, 0, winreg.KEY_SET_VALUE | KEY_WOW64_64KEY
                    )
                    try:
                        winreg.DeleteKey(parent, leaf)
                    finally:
                        winreg.CloseKey(parent)
            except OSError:
                pass


def restore_service_entry(entry: dict[str, Any], dry_run: bool = False) -> None:
    for raw in entry.get("values", []):
        restore_registry_entry(raw, dry_run=dry_run)
    log(f"  OK  SERVICE {entry.get('name', '?')}")


def restore_snapshot(path: Path, dry_run: bool = False) -> tuple[bool, int]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        log(f"ОШИБКА чтения {path.name}: {exc}")
        return False, 1
    status = str(payload.get("status", "unknown"))
    if status == "rolled_back":
        log(f"Пропуск {path.name}: уже откатан.")
        return True, 0
    log("")
    log(f"Снимок: {payload.get('id', path.stem)}")
    log(f"Описание: {payload.get('description', '—')}")
    log(f"Создан: {payload.get('created_at', '—')} · статус: {status}")

    errors = 0
    for entry in reversed(payload.get("registry", [])):
        try:
            restore_registry_entry(entry, dry_run=dry_run)
        except Exception as exc:  # noqa: BLE001
            errors += 1
            log(f"  ERR {entry.get('key', '?')} :: {exc}")
    for entry in reversed(payload.get("services", [])):
        try:
            restore_service_entry(entry, dry_run=dry_run)
        except Exception as exc:  # noqa: BLE001
            errors += 1
            log(f"  ERR service {entry.get('name', '?')} :: {exc}")

    if not dry_run:
        payload["status"] = "rolled_back" if errors == 0 else "rollback_failed"
        payload["rolled_back_at"] = datetime.now().isoformat(timespec="seconds")
        payload["rollback_errors"] = errors
        try:
            write_json_atomic(path, payload)
        except OSError as exc:
            log(f"  ! Не удалось обновить статус снимка: {exc}")
    log(f"Итог {path.name}: {'успешно' if errors == 0 else f'ошибок {errors}'}")
    return errors == 0, errors


def write_json_atomic(path: Path, payload: Any) -> None:
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            try:
                os.unlink(temp_name)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Snapshot discovery / UI
# ---------------------------------------------------------------------------


def snapshots() -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    if not BACKUP_DIR.exists():
        return result
    for path in sorted(BACKUP_DIR.glob("snapshot_*.json"), reverse=True):
        try:
            payload = json.loads(path.read_text(encoding="utf-8-sig"))
            payload["_path"] = str(path)
            result.append(payload)
        except (OSError, ValueError):
            continue
    return result


def list_snapshots() -> None:
    items = snapshots()
    log("")
    log(f"Папка снимков: {BACKUP_DIR}")
    if not items:
        log("Снимки не найдены.")
        return
    log(f"Найдено снимков: {len(items)}")
    log("")
    for index, item in enumerate(items, start=1):
        count = len(item.get("registry", [])) + len(item.get("services", []))
        log(
            f"{index:>2}. {item.get('id', '?')}  [{item.get('status', '?')}]  "
            f"{item.get('created_at', '?')}  {item.get('description', '')}  ({count} записей)"
        )
    log("")


def choose_interactive() -> list[Path]:
    items = snapshots()
    if not items:
        log("Снимки не найдены. Откатывать нечего.")
        return []
    list_snapshots()
    choice = input(
        "Введите номер снимка, 'latest' (последний), 'all' (все) или 'q' для выхода: "
    ).strip().casefold()
    if choice in ("q", "quit", "exit", ""):
        return []
    if choice in ("all", "все"):
        return [Path(item["_path"]) for item in items if item.get("status") != "rolled_back"]
    if choice in ("latest", "последний"):
        for item in items:
            if item.get("status") != "rolled_back":
                return [Path(item["_path"])]
        return []
    try:
        index = int(choice)
        if 1 <= index <= len(items):
            return [Path(items[index - 1]["_path"])]
    except ValueError:
        pass
    log("Некорректный выбор.")
    return []


def run(paths: list[Path], yes: bool, dry_run: bool, pause: bool) -> int:
    if not paths:
        return 0
    if not yes and not dry_run:
        log("")
        log("Будут восстановлены следующие снимки (сначала новые):")
        for path in paths:
            log(f"  • {path.name}")
        answer = input("Продолжить? [y/N]: ").strip().casefold()
        if answer not in ("y", "yes", "д", "да"):
            log("Отменено.")
            return 0

    total_errors = 0
    for path in paths:
        ok, errors = restore_snapshot(path, dry_run=dry_run)
        total_errors += errors
        if not ok and not dry_run:
            log("  ! Снимок отмечен как rollback_failed. Можно запустить откат ещё раз.")
    log("")
    if dry_run:
        log("Dry-run завершён. Изменения не вносились.")
    elif total_errors == 0:
        log("ГОТОВО: все доступные изменения восстановлены.")
    else:
        log(f"ЗАВЕРШЕНО С ОШИБКАМИ: {total_errors}. Проверьте журнал {LOG_FILE}.")
    if pause:
        try:
            input("\nНажмите Enter, чтобы закрыть…")
        except EOFError:
            pass
    return 0 if total_errors == 0 else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=APP_TITLE)
    parser.add_argument("--list", action="store_true", help="показать снимки")
    parser.add_argument("--latest", action="store_true", help="восстановить последний снимок")
    parser.add_argument("--all", action="store_true", help="восстановить все снимки")
    parser.add_argument("--id", help="восстановить снимок по ID")
    parser.add_argument("--snapshot", help="путь к JSON-снимку")
    parser.add_argument("--yes", action="store_true", help="без интерактивного подтверждения")
    parser.add_argument("--dry-run", action="store_true", help="только показать действия")
    parser.add_argument("--pause", action="store_true", help="пауза в конце")
    parser.add_argument("--elevated", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--no-elevate", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    if (
        not is_admin()
        and not args.no_elevate
        and not args.elevated
        and os.environ.get("PCGO_SKIP_ELEVATION") != "1"
    ):
        elevate_and_exit(sys.argv[1:])

    log("=" * 68)
    log(APP_TITLE)
    log(f"Права администратора: {'да' if is_admin() else 'НЕТ'}")
    log(f"Рабочая папка: {BASE_DIR}")

    if args.list:
        list_snapshots()
        if args.pause:
            try:
                input("\nНажмите Enter…")
            except EOFError:
                pass
        return 0

    items = snapshots()
    selectable = [item for item in items if item.get("status") != "rolled_back"]
    paths: list[Path] = []
    if args.snapshot:
        paths = [Path(args.snapshot)]
    elif args.id:
        paths = [Path(item["_path"]) for item in items if str(item.get("id")) == args.id]
        if not paths:
            log(f"Снимок с ID {args.id} не найден.")
            return 1
    elif args.all:
        paths = [Path(item["_path"]) for item in selectable]
    elif args.latest:
        if selectable:
            paths = [Path(selectable[0]["_path"])]
    else:
        paths = choose_interactive()
        if paths:
            args.yes = False

    if not paths:
        log("Нет снимков для восстановления.")
        return 0
    return run(paths, yes=args.yes, dry_run=args.dry_run, pause=args.pause)


if __name__ == "__main__":
    raise SystemExit(main())
