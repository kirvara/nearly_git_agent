---
id: "29d0b032"
title: "pathfinding_project"
content_type: "markdown"
imported_from: "core/pathfinding.py"
imported_at: "2026-06-12T18:52:30.810414"
modified: "2026-06-12T18:52:30.810414"
---

pathfinding_project/
│
├── main.py                          # Точка входа
├── requirements.txt                 # Зависимости
│
├── core/                            # Ядро приложения
│   ├── __init__.py
│   ├── pathfinding.py              # A* алгоритм и поиск пути
│   ├── grid.py                     # Управление сеткой (точки, препятствия)
│   └── constants.py                # Константы (размеры, настройки)
│
├── ui/                              # Пользовательский интерфейс
│   ├── __init__.py
│   ├── main_window.py              # Главное окно
│   ├── canvas_widget.py            # Canvas для отображения карты
│   ├── top_panel.py                # Верхняя панель с выбором карты
│   ├── menu.py                     # Меню приложения
│   └── dialogs.py                  # Диалоговые окна
│
├── data/                            # Работа с данными
│   ├── __init__.py
│   ├── map_manager.py              # Загрузка/управление картами
│   ├── save_load.py                # Сохранение/загрузка состояния
│   └── resources.py                # Пути к ресурсам
│
├── utils/                           # Вспомогательные модули
│   ├── __init__.py
│   ├── geometry.py                 # Геометрические вычисления
│   └── camera.py                   # Управление камерой (zoom, drag)
│
├── assets/                          # Ресурсы
│   ├── map.png
│   ├── marker.png
│   └── maps/
│       ├── лагри.png
│       ├── акватория.png
│       ├── одиллита.png
│       └── хакабон.png
│
└── data_storage/                    # Сохранённые состояния (создаётся при запуске)
    └── map_state_multi.json
