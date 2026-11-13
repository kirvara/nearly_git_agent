# -*- coding: utf-8 -*-
"""
Пакет git-операций для NearlyGitAgent.

Публичный API пакета:
- базовая инфраструктура (GIT_PREFIX, _git, run_git_args) — из _base;
- чтение состояния дерева (status, diff, detect_scope) — из status;
- история и ревизии — из log;
- работа с ветками — из branch;
- создание коммита — из commit.
"""

from core.git_ops._base import (
    GIT_PREFIX,
    _git,
    run_git_args,
)

from core.git_ops.status import (
    has_commits,
    git_status,
    git_status_porcelain,
    git_diff,
    detect_scope,
)

from core.git_ops.log import (
    get_last_commit_message,
    amend_commit_message,
    git_log,
    git_head_hash,
    git_ls_files,
    git_show_file,
    git_commit_files,
)

from core.git_ops.branch import (
    git_current_branch,
    git_branch_list,
    git_branch_create,
    git_branch_switch,
)

from core.git_ops.commit import (
    git_commit,
)

__all__ = [
    'GIT_PREFIX',
    '_git',
    'run_git_args',
    'has_commits',
    'get_last_commit_message',
    'amend_commit_message',
    'git_status',
    'git_status_porcelain',
    'git_log',
    'git_diff',
    'git_current_branch',
    'git_head_hash',
    'git_branch_list',
    'git_branch_create',
    'git_branch_switch',
    'git_commit',
    'git_ls_files',
    'git_show_file',
    'git_commit_files',
    'detect_scope',
]