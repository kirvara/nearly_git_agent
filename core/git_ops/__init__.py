"""
Пакет git-операций для NearlyGitAgent.

Публичный API пакета:
- базовая инфраструктура (GIT_PREFIX, _git, run_git_args) — из _base;
- чтение состояния дерева (status, diff, detect_scope, файлы между
  ревизиями, исходники программы) — из status;
- история и ревизии — из log;
- работа с ветками — из branch;
- слияние веток (merge, конфликты) — из merge;
- коммиты ветки (список, разбор CC, изменённые файлы) — из commits;
- граф коммитов и ASCII-рендер — из graph;
- создание коммита — из commit.
"""

from core.git_ops._base import (
    GIT_PREFIX,
    _git,
    run_git_args,
)
from core.git_ops.branch import (
    get_all_branches,
    get_branch_origin,
    git_branch_create,
    git_branch_list,
    git_branch_origin,
    git_branch_switch,
    git_current_branch,
)
from core.git_ops.commit import (
    git_commit,
)
from core.git_ops.commits import (
    get_commits_in_branch,
    get_files_in_branch,
    parse_commit_subject,
)
from core.git_ops.graph import (
    get_commit_graph,
    render_graph_ascii,
)
from core.git_ops.log import (
    amend_commit_message,
    get_last_commit_message,
    git_commit_files,
    git_head_hash,
    git_log,
    git_ls_files,
    git_show_file,
)
from core.git_ops.merge import (
    branch_exists,
    check_working_tree_clean,
    get_conflict_files,
    get_local_branches,
    get_merge_files,
    git_merge,
    git_merge_base,
    is_already_merged,
)
from core.git_ops.status import (
    changed_files_between,
    detect_scope,
    git_diff,
    git_status,
    git_status_porcelain,
    has_commits,
    touches_program_sources,
)

__all__ = [
    'GIT_PREFIX',
    '_git',
    'amend_commit_message',
    'branch_exists',
    'changed_files_between',
    'check_working_tree_clean',
    'detect_scope',
    'get_all_branches',
    'get_branch_origin',
    'get_commit_graph',
    'get_commits_in_branch',
    'get_conflict_files',
    'get_files_in_branch',
    'get_last_commit_message',
    'get_local_branches',
    'get_merge_files',
    'git_branch_create',
    'git_branch_list',
    'git_branch_origin',
    'git_branch_switch',
    'git_commit',
    'git_commit_files',
    'git_current_branch',
    'git_diff',
    'git_head_hash',
    'git_log',
    'git_ls_files',
    'git_merge',
    'git_merge_base',
    'git_show_file',
    'git_status',
    'git_status_porcelain',
    'has_commits',
    'is_already_merged',
    'parse_commit_subject',
    'render_graph_ascii',
    'run_git_args',
    'touches_program_sources',
]
