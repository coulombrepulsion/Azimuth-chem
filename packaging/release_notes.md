**Азимут {version}** — программа по квантовой химии: Атлас, Компас, Секстант, Спектр.

| Система | Файл |
|---|---|
| macOS на Apple Silicon | `Azimuth-{version}-macOS-arm64.dmg` — откройте и перетащите «Азимут» в «Программы» |
| Windows x64 | `Azimuth-Setup-{version}.exe` — ставится без прав администратора |
| Linux x86_64 | `Azimuth-{version}-Linux-x86_64.AppImage` — разрешите запуск (`chmod +x`) и откройте; то же папкой — `Azimuth-{version}-Linux-x86_64.tar.gz`; из исходного кода — Source code и `Launch-Linux.sh` |

`Azimuth-macOS-arm64.dmg`, `Azimuth-Setup-Windows-x64.exe` и `Azimuth-Linux-x86_64.AppImage` — те же файлы под именем без версии (на них ведёт кнопка сайта); SHA-256 — в файлах `.sha256` рядом.

Программа не подписана. Первый запуск: macOS — «Системные настройки → Конфиденциальность и безопасность → Всё равно открыть»; Windows — «Подробнее → Выполнить в любом случае». AppImage Linux появляется в выпуске через несколько минут после установщиков; без FUSE — `libfuse2` (Ubuntu 22.04) или `libfuse2t64` (24.04), или ключ `--appimage-extract-and-run`.

Что нового — [CHANGELOG.md](https://github.com/coulombrepulsion/Azimuth-chem/blob/v{version}/CHANGELOG.md). Руководство пользователя — `Azimuth-manual-ru.pdf` (`-en`, `-zh`) в этом выпуске и меню программы «Справка → Руководство».

---

**Azimuth {version}** — a quantum chemistry program. macOS (Apple Silicon): the `.dmg`; Windows x64: the `Setup` `.exe`; Linux x86_64: the `.AppImage` (or the same program as a folder, `.tar.gz`; or the source code with `Launch-Linux.sh`). The program is not signed: on the first start allow it once (macOS: System Settings → Privacy & Security → Open Anyway; Windows: More info → Run anyway). Changes: [CHANGELOG.md](https://github.com/coulombrepulsion/Azimuth-chem/blob/v{version}/CHANGELOG.md).
