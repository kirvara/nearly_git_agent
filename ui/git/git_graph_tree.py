"""Дерево графа веток + панель просмотра коммита для вкладки «Git».

Класс GitGraphTree: Frame + Treeview (слева) + панель просмотра (справа).
Образец — FilesTree (ui/files_tree.py): ленивое раскрытие по клику,
плейсхолдер «…», порционная подгрузка. Про gui не знает; правка
сообщения — через callback on_edit_message(commit_info).

Верхний уровень — ветки (текущая помечена '●'), по умолчанию все
свёрнуты. При первом раскрытии ветки подтягиваются её коммиты
(git log порциями по BATCH_SIZE, read-only). В конце списка
псевдоузел «… ещё N» — при раскрытии досыпает следующую порцию.

Клик по коммиту заполняет правую панель: Тип / Область / Заголовок /
Тело / Хэш / Родители. Редактируемость сообщения: только коммит,
совпадающий с HEAD репозитория (его можно править amend'ом без
переписывания истории). Остальные — «коммит ушёл в историю».

В панели просмотра работает контекстное меню по правой кнопке
(«Выделить всё» / «Копировать»), Ctrl+A и Ctrl+C. Копируется
выделение, при его отсутствии — весь текст. Пункта «Вставить» нет:
панель read-only, редактирование запрещено.

Идентификаторы узлов (iid):
- ветка:       'branch:<имя>';
- коммит:      'commit:<полный hash>';
- порция:      'batch:<имя>:<offset>' (псевдоузел «ещё»);
- плейсхолдер: 'PLACEHOLDER + iid родителя' — маркер «раскроем по клику».
Имя ветки не содержит ':' (запрещён в рефах), поэтому разбор iid
через rpartition безопасен.
"""

import re
import tkinter as tk
from tkinter import ttk

from core import git_ops

PLACEHOLDER = '__graph_placeholder__'   # маркер неразвёрнутого узла
BATCH_SIZE = 50                         # коммитов за одну подгрузку

# Разделители для git log --format: поля внутри записи и конец записи.
_FIELD = '\x1f'
_RECORD = '\x1e'


class GitGraphTree:
    """Виджет дерева графа веток с панелью просмотра коммита.

    Использование:
        gt = GitGraphTree(parent, root_path, on_edit_message=...)
        gt.widget.pack(fill=tk.BOTH, expand=True)
        gt.refresh()
    """
    def __init__(self, parent, root_path, on_edit_message=None):
        self._root_path = root_path
        self._on_edit_message = on_edit_message
        self._commits = {}          # iid -> {'hash','subject','body','parents'}
        self._current_commit = None # info выбранного коммита (для кнопки)

        # --- Внешний Frame ---
        self.frame = tk.Frame(parent, bg='#2c3e50')

        pane = tk.PanedWindow(
            self.frame,
            orient=tk.HORIZONTAL,
            bg='#2c3e50',
            sashwidth=4,
            bd=0,
        )
        pane.pack(fill=tk.BOTH, expand=True)

        self._build_tree(pane)
        self._build_view(pane)

    # ------------------------------------------------------------------
    # Сборка виджетов
    # ------------------------------------------------------------------

    def _build_tree(self, pane):
        """Левая панель: Treeview с ветками и коммитами."""
        tree_frame = tk.Frame(pane, bg='#2c3e50')

        self.tree = ttk.Treeview(
            tree_frame,
            show='tree',
            selectmode='browse',
        )
        self.tree.column('#0', width=360, stretch=True)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scroll_y = ttk.Scrollbar(
            tree_frame, orient=tk.VERTICAL, command=self.tree.yview,
        )
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.config(yscrollcommand=scroll_y.set)

        self.tree.bind('<<TreeviewOpen>>', self._on_open)
        self.tree.bind('<Double-1>', self._on_double_click)
        self.tree.bind('<<TreeviewSelect>>', self._on_select)

        # Текущая ветка: цветная строка верхнего уровня (видна и в
        # свёрнутом виде — тег держится на узле независимо от open).
        self.tree.tag_configure(
            'current',
            background='#4a6785',
            foreground='#ecf0f1',
            font=('Segoe UI', 10, 'bold'),
        )

        # sticky='nsew': без него панель не растягивается до правой
        # границы слота (умолчание 'nsw'), и у скроллбара остаётся
        # пустая полоса до разделителя.
        pane.add(tree_frame, minsize=280, width=380, sticky='nsew')

    def _build_view(self, pane):
        """Правая панель: просмотр коммита (read-only)."""
        view = tk.Frame(pane, bg='#2c3e50', padx=10, pady=10)
        # sticky='nsew' — та же причина, что и у левой панели.
        pane.add(view, minsize=300, width=440, sticky='nsew')

        # Нижнюю строку пакуем ПЕРВОЙ: main с expand=True забирает
        # всё пространство, и упакованный после него фрейм сжимается
        # в нулевую высоту — пометка и кнопка пропали бы.
        self._view_edit_frame = tk.Frame(view, bg='#2c3e50')
        self._view_edit_frame.pack(side=tk.BOTTOM, fill=tk.X)

        main = tk.Frame(view, bg='#2c3e50')
        main.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.view_text = tk.Text(
            main,
            font=('Consolas', 10),
            wrap=tk.WORD,
            bg='#2c3e50',
            fg='#ecf0f1',
            bd=0,
            highlightthickness=0,
            padx=4,
            pady=4,
            state=tk.DISABLED,
        )
        self.view_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        view_scroll = ttk.Scrollbar(
            main, orient=tk.VERTICAL, command=self.view_text.yview,
        )
        view_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.view_text.config(yscrollcommand=view_scroll.set)

        self.view_text.tag_config('info', foreground='#3498db')
        self.view_text.tag_config('dim', foreground='#95a5a6')
        self.view_text.tag_config('ok', foreground='#2ecc71')
        self.view_text.tag_config('fail', foreground='#e74c3c')

        self._edit_note = tk.Label(
            self._view_edit_frame,
            text='',
            font=('Segoe UI', 9),
            bg='#2c3e50',
            fg='#95a5a6',
            anchor='w',
        )
        self._edit_note.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._edit_btn = tk.Button(
            self._view_edit_frame,
            text='Изменить сообщение…',
            font=('Segoe UI', 9, 'bold'),
            bg='#3498db',
            fg='white',
            bd=0,
            padx=10,
            cursor='hand2',
            activebackground='#2980b9',
            command=lambda: self._on_edit_clicked(),
        )

        # Контекстное меню по правой кнопке + Ctrl+A + Ctrl+C.
        self.view_text.bind('<Button-3>', self._view_menu)
        self.view_text.bind('<Control-a>', self._on_ctrl_a)
        self.view_text.bind('<Control-A>', self._on_ctrl_a)
        self.view_text.bind('<Control-c>', self._copy_view)
        self.view_text.bind('<Control-C>', self._copy_view)

        self._show_empty()

    # ------------------------------------------------------------------
    # Публичный интерфейс
    # ------------------------------------------------------------------

    @property
    def widget(self):
        """Frame для упаковки на вкладке."""
        return self.frame

    def refresh(self):
        """Полностью перечитать список веток (сброс раскрытий)."""
        self._commits = {}
        self._current_commit = None
        self._show_empty()

        for item in self.tree.get_children(''):
            self.tree.delete(item)

        cwd = self._root_path
        current = git_ops.git_current_branch(cwd=cwd) or ''
        res = git_ops.get_local_branches(cwd=cwd)
        branches = res.get('branches', []) or []

        if not branches:
            self.tree.insert(
                '', 'end', text='(веток нет — репозиторий пуст?)',
            )
            return

        for name in branches:
            iid = f'branch:{name}'
            label = f'● {name}' if name == current else name
            tags = ('current',) if name == current else ()
            self.tree.insert(
                '', 'end', iid=iid, text=label, open=False, tags=tags,
            )
            # Плейсхолдер, чтобы узел выглядел раскрываемым.
            self.tree.insert(iid, 'end', text='…', iid=f'{PLACEHOLDER}{iid}')


    def show_notice(self, text):
        """Показать короткое сообщение в панели просмотра (без коммита)."""
        self._current_commit = None
        self._write_view([(text + '\n', 'info')])
        self._edit_note.config(text='')
        self._edit_btn.pack_forget()

    # ------------------------------------------------------------------
    # Панель просмотра
    # ------------------------------------------------------------------

    def _show_empty(self):
        """Панель без выбранного коммита."""
        self._write_view([
            ('Выберите коммит слева…\n', 'dim'),
            (
                'Ветки раскрываются по клику; '
                'коммиты подгружаются порциями.\n',
                'dim',
            ),
        ])
        self._edit_note.config(text='')
        self._edit_btn.pack_forget()

    def _write_view(self, parts):
        """Перезаписать панель просмотра: parts — список (текст, тег)."""
        self.view_text.config(state=tk.NORMAL)
        self.view_text.delete('1.0', tk.END)
        for text, tag in parts:
            self.view_text.insert(tk.END, text, tag)
        self.view_text.see('1.0')
        self.view_text.config(state=tk.DISABLED)

    def _head_hash(self):
        """Полный хэш HEAD репозитория. None — если не удалось."""
        res = git_ops.run_git_args(
            ['rev-parse', 'HEAD'], cwd=self._root_path,
        )
        if not res.get('success'):
            return None
        return (res.get('stdout') or '').strip() or None

    def _show_commit(self, info):
        """Заполнить панель просмотра выбранным коммитом."""
        self._current_commit = info

        commit_type, scope = self._cc_fields(info['subject'])

        lines = [
            (f"Тип: {commit_type or '—'}\n", 'info'),
            (f"Область: {scope or '—'}\n", 'info'),
            (f"Заголовок: {info['subject']}\n", 'ok'),
            (f"Хэш: {info['hash'][:7]}\n", 'dim'),
            (f"Родители: {', '.join(info['parents']) or '—'}\n", 'dim'),
        ]
        if info['body']:
            lines.append(('\nТело:\n', 'dim'))
            lines.append((info['body'].rstrip() + '\n', ''))
        else:
            lines.append(('\nТело: (нет)\n', 'dim'))

        self._write_view(lines)

        head = self._head_hash()
        editable = bool(head) and (info['hash'] == head)
        if editable:
            self._edit_note.config(
                text='Коммит HEAD — сообщение можно изменить.',
                fg='#2ecc71',
            )
            self._edit_btn.pack(side=tk.RIGHT, padx=(5, 0))
        else:
            self._edit_note.config(
                text='Коммит ушёл в историю — сообщение не редактируется.',
                fg='#95a5a6',
            )
            self._edit_btn.pack_forget()

    def _cc_fields(self, subject):
        """Тип и область из заголовка conventional commits.

        Сначала пробуем штатный разбор ядра; если он недоступен или
        вернул не словарь с type/scope — локальный разбор по шаблону
        'тип(область): заголовок'.
        """
        try:
            parsed = git_ops.parse_commit_subject(subject)
        except Exception:
            parsed = None
        if isinstance(parsed, dict) and ('type' in parsed or 'scope' in parsed):
            return parsed.get('type') or '', parsed.get('scope') or ''

        match = re.match(
            r'^([A-Za-zА-Яа-я]+)(?:\(([^)]*)\))?\s*:\s*(.*)$',
            subject or '',
        )
        if match:
            return match.group(1), match.group(2) or ''
        return '', ''

    def _select_all_view(self):
        """Выделить весь текст панели просмотра."""
        self.view_text.tag_remove('sel', '1.0', tk.END)
        self.view_text.tag_add('sel', '1.0', tk.END)

    def _copy_view(self, event=None):
        """Скопировать в буфер: выделение, если есть, иначе весь текст."""
        try:
            selected = self.view_text.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            selected = ''
        text = selected or self.view_text.get('1.0', tk.END)
        if not text.strip():
            return 'break'
        self.frame.clipboard_clear()
        self.frame.clipboard_append(text)
        return 'break'

    def _on_ctrl_a(self, event):
        """Ctrl+A в панели просмотра: выделить всё, встроенное — гасим."""
        self._select_all_view()
        return 'break'

    def _view_menu(self, event):
        """Контекстное меню панели просмотра: выделить всё / копировать."""
        menu = tk.Menu(self.frame, tearoff=0)
        menu.add_command(label='Выделить всё', command=self._select_all_view)
        menu.add_command(label='Копировать', command=self._copy_view)
        menu.tk_popup(event.x_root, event.y_root)
        return 'break'

    def _on_edit_clicked(self):
        """Кнопка «Изменить сообщение…» — наружу через callback."""
        if self._on_edit_message and self._current_commit:
            self._on_edit_message(self._current_commit)

    # ------------------------------------------------------------------
    # Дерево: обработчики
    # ------------------------------------------------------------------

    def _on_select(self, event):
        """Клик по узлу: коммит → панель просмотра, ветка → подсказка."""
        sel = self.tree.selection()
        if not sel:
            return
        item = sel[0]
        if item.startswith(PLACEHOLDER):
            return
        if item.startswith('commit:'):
            info = self._commits.get(item)
            if info:
                self._show_commit(info)
            return
        if item.startswith('branch:'):
            name = item[len('branch:'):]
            self.show_notice(
                f'Ветка «{name}»: раскройте узел, чтобы увидеть коммиты.'
            )

    def _on_open(self, event):
        """Узел раскрыт индикатором — подгрузить содержимое."""
        item = self.tree.focus()
        if not item or item.startswith(PLACEHOLDER):
            return
        if item.startswith('batch:'):
            branch, offset = self._parse_batch_iid(item)
            self._load_batch(branch, offset)
            return
        if item.startswith('branch:'):
            children = self.tree.get_children(item)
            if children and children[0].startswith(PLACEHOLDER):
                # Ветка раскрыта впервые — заменяем плейсхолдер порцией.
                self.tree.delete(children[0])
                self._load_batch(item[len('branch:'):], 0)

    def _on_double_click(self, event):
        """Двойной клик: раскрыть/свернуть узел (повторяет FilesTree)."""
        sel = self.tree.selection()
        if not sel:
            return
        item = sel[0]
        if item.startswith('batch:'):
            branch, offset = self._parse_batch_iid(item)
            self._load_batch(branch, offset)
            return 'break'
        if item.startswith(PLACEHOLDER):
            return 'break'
        children = self.tree.get_children(item)
        if children and children[0].startswith(PLACEHOLDER):
            self.tree.delete(children[0])
            self._load_batch(item[len('branch:'):], 0)
            self.tree.item(item, open=True)
        else:
            self.tree.item(item, open=not self.tree.item(item, 'open'))
        return 'break'

    # ------------------------------------------------------------------
    # Подгрузка коммитов
    # ------------------------------------------------------------------

    def _load_batch(self, branch, offset):
        """Подгрузить очередную порцию коммитов ветки branch.

        Порция — BATCH_SIZE коммитов начиная с offset (git log
        --skip, read-only). Старый псевдоузел «ещё» удаляется,
        при остатке добавляется новый с обновлённым счётчиком.
        """
        parent_iid = f'branch:{branch}'
        batch_iid = f'batch:{branch}:{offset}'
        if self.tree.exists(batch_iid):
            self.tree.delete(batch_iid)

        res = git_ops.run_git_args(
            [
                'log',
                f'--format=%H{_FIELD}%s{_FIELD}%b{_FIELD}%P{_RECORD}',
                '--skip', str(offset),
                '-n', str(BATCH_SIZE),
                branch, '--',
            ],
            cwd=self._root_path,
        )
        if not res.get('success'):
            self.tree.insert(
                parent_iid, 'end',
                text='Ошибка: ' + (res.get('stderr') or '').strip(),
            )
            return

        raw = res.get('stdout') or ''
        records = [r for r in raw.split(_RECORD) if r.strip()]
        if not records:
            self.tree.insert(parent_iid, 'end', text='(нет коммитов)')
            return

        for record in records:
            parts = record.strip().split(_FIELD)
            full_hash = parts[0] if parts else ''
            if not full_hash:
                continue
            subject = parts[1] if len(parts) > 1 else ''
            body = parts[2] if len(parts) > 2 else ''
            parents = parts[3].split() if len(parts) > 3 else []
            iid = f'commit:{full_hash}'
            if self.tree.exists(iid):
                # Коммит уже показан в другой ветке — не дублируем.
                continue
            self._commits[iid] = {
                'hash': full_hash,
                'subject': subject,
                'body': body,
                'parents': parents,
                'branch': branch,
            }
            self.tree.insert(
                parent_iid, 'end', iid=iid,
                text=f'{full_hash[:7]} {subject}',
            )

        if len(records) == BATCH_SIZE:
            remaining = self._remaining_count(branch, offset + BATCH_SIZE)
            self.tree.insert(
                parent_iid, 'end',
                iid=f'batch:{branch}:{offset + BATCH_SIZE}',
                text=f'… ещё {remaining}' if remaining else '… ещё',
            )

    def _remaining_count(self, branch, shown):
        """Сколько коммитов ветки ещё не показано (rev-list --count)."""
        res = git_ops.run_git_args(
            ['rev-list', '--count', branch], cwd=self._root_path,
        )
        if not res.get('success'):
            return 0
        try:
            total = int((res.get('stdout') or '0').strip())
        except ValueError:
            return 0
        return max(total - shown, 0)

    def _parse_batch_iid(self, item):
        """'batch:<ветка>:<offset>' → (ветка, offset)."""
        rest = item[len('batch:'):]
        branch, _, offset_s = rest.rpartition(':')
        try:
            offset = int(offset_s)
        except ValueError:
            offset = 0
        return branch, offset