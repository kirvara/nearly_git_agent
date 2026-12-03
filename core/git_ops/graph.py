"""Граф коммитов: структура данных для визуализации ветвей.

- get_commit_graph() — коммиты всех веток с родителями, ссылками
  на ветки и признаком текущей ветки;
- render_graph_ascii() — текстовый рендер структуры (без git).

Структура рассчитана на два потребителя: консольный ASCII-рендер
и будущую графическую вкладку.
"""

from core.git_ops._base import _git


def _empty_graph():
    return {'commits': [], 'current': None, 'branches': []}


def get_commit_graph(cwd=None, max_commits=200):
    """Коммиты всех веток от новых к старым.

    Возвращает словарь:
    - 'commits' — список {'hash', 'parents', 'subject', 'branches'};
      parents — список хэшей, branches — имена веток, указывающих
      на коммит;
    - 'current' — имя текущей ветки (или None);
    - 'branches' — все встреченные имена веток.

    При недоступности git или пустом репозитории — пустая структура.
    """
    if not _git(['rev-parse', '--git-dir'], cwd=cwd)['success']:
        return _empty_graph()
    res = _git([
        'log', '--all', '--date-order',
        '--max-count={}'.format(max_commits),
        '--format=%H%x1f%P%x1f%D%x1f%s',
    ], cwd=cwd)
    if not res['success']:
        return _empty_graph()

    commits = []
    branch_names = []
    current = None
    for line in res['stdout'].splitlines():
        if not line.strip():
            continue
        parts = line.split('\x1f', 3)
        if len(parts) != 4:
            continue
        hash_, parents_s, refs_s, subject = parts
        commit_branches = []
        for ref in (r.strip() for r in refs_s.split(',') if r.strip()):
            if ref == 'HEAD':
                continue
            if ref.startswith('HEAD -> '):
                current = ref[len('HEAD -> '):]
                commit_branches.append(current)
                continue
            if ref.startswith('tag: '):
                continue
            commit_branches.append(ref)
        for name in commit_branches:
            if name not in branch_names:
                branch_names.append(name)
        commits.append({
            'hash': hash_,
            'parents': parents_s.split() if parents_s else [],
            'subject': subject,
            'branches': commit_branches,
        })

    if current is None:
        cur_res = _git(['rev-parse', '--abbrev-ref', 'HEAD'], cwd=cwd)
        if cur_res['success']:
            name = cur_res['stdout'].strip()
            if name and name != 'HEAD':
                current = name
                if current not in branch_names:
                    branch_names.append(current)

    return {
        'commits': commits,
        'current': current,
        'branches': branch_names,
    }


def render_graph_ascii(graph, current=None):
    """Текстовый рендер графа коммитов.

    Дорожки ветвей: '*' узел коммита, '|' активная ветвь, ' '
    пустая дорожка. Дорожки разделяет один пробел, свободные
    дорожки правее узла не рисуются. Если один и тот же коммит
    оказался вершиной нескольких дорожек — остаётся первая,
    остальные освобождаются. У коммитов с ветками в конце строки
    подпись '[имя]', у текущей ветки добавляется ' *'.
    Чистая функция: git не вызывает, вход — структура graph.
    """
    if current is None:
        current = graph.get('current')

    lanes = []
    lines = []

    def collapse():
        # Один и тот же коммит в нескольких дорожках — оставить
        # первую, остальные освободить.
        seen = set()
        for i, tip in enumerate(lanes):
            if tip is None:
                continue
            if tip in seen:
                lanes[i] = None
            else:
                seen.add(tip)

    for commit in graph.get('commits', []):
        collapse()
        hash_ = commit['hash']
        if hash_ in lanes:
            lane = lanes.index(hash_)
        else:
            lane = None
            for i, tip in enumerate(lanes):
                if tip is None:
                    lane = i
                    break
            if lane is None:
                lanes.append(None)
                lane = len(lanes) - 1

        # Рисуем дорожки до последней активной правее узла.
        last = lane
        for i in range(lane + 1, len(lanes)):
            if lanes[i]:
                last = i

        row = []
        for i in range(last + 1):
            if i == lane:
                row.append('*')
            elif lanes[i]:
                row.append('|')
            else:
                row.append(' ')

        label = ''
        names = list(commit.get('branches') or [])
        if names:
            shown = []
            for name in names:
                if name == current:
                    shown.append(name + ' *')
                else:
                    shown.append(name)
            label = ' [{}]'.format(', '.join(shown))

        lines.append(' '.join(row) + ' ' + commit['subject'] + label)

        parents = commit['parents']
        if not parents:
            lanes[lane] = None
        else:
            lanes[lane] = parents[0]
            for parent in parents[1:]:
                if parent not in lanes:
                    lanes.append(parent)

    return '\n'.join(lines)
