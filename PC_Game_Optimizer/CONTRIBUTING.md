# Сборка и запуск

1. Установите Python 3.10–3.12.
2. Создайте окружение и зависимости:
   ```bat
   install.bat
   ```
3. Запустите приложение из исходников:
   ```bat
   run.bat
   ```
4. Соберите `.exe`:
   ```bat
   build_exe.bat
   ```
5. Соберите установщик (нужен NSIS 3, см. `installer/build_setup.bat`):
   ```bat
   installer\build_setup.bat
   ```

Обновить скриншоты для README (реальный UI, демонстрационные данные, без
системных твиков):

```bat
.venv\Scripts\python.exe tools\capture_screenshots.py
```

Перед отправкой изменений:

```bat
.venv\Scripts\python.exe -m compileall -q app main.py
.venv\Scripts\python.exe -m pytest -q
```

Не коммитьте `data/`, `backups/`, `logs/`, `dist/`, `build/` и `.venv/` — они
исключены через `.gitignore`.
