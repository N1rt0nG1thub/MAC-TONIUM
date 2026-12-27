# Contributing to MAC-TONIUM

Спасибо за интерес к развитию **MAC-TONIUM**!

## Как добавить фикс для игры

1. Откройте `mac_tonium/gamedb.py`.
2. Добавьте новую запись `GameFix` в список `BUILTIN_FIXES` с точными `exe_patterns`, рекомендуемым бэкендом для Apple Silicon и отдельным `hackintosh_backend`.
3. Добавьте проверку в `tests/test_mac_tonium.py`.
4. Прогоните тесты:
   ```bash
   python3 -m unittest discover -s tests -v
   ```
5. Откройте Pull Request с описанием железа, на котором проверялась игра.

## Как предложить отчёт без кода

Создайте Issue по шаблону **Game Compatibility Report** — приложите результат `mac-tonium doctor --export report.md`.
