# -*- coding: utf-8 -*-
"""Тесты для модуля core.projects."""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import projects


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------

def _make_project_dir(parent: str, name: str, with_git: bool = True) -> str:
    """Создать каталог проекта (опционально с .git)."""
    path = os.path.join(parent, name)
    os.makedirs(path, exist_ok=True)
    if with_git:
        os.makedirs(os.path.join(path, ".git"), exist_ok=True)
    return path


class _WorkspaceCase(unittest.TestCase):
    """Базовый класс: временное workspace с проектами.

    Раскладка:
        <tmp>/projects.json
        <tmp>/projects/<name>/    <- корень NGA (is_root)
        <tmp>/projects/other/     <- соседний проект
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = self._tmp.name
        self.projects_container = os.path.join(self.ws, "projects")
        os.makedirs(self.projects_container, exist_ok=True)
        # Корень NGA
        self.root = _make_project_dir(self.projects_container, "nearly_git_agent")
        # Соседний проект
        self.other = _make_project_dir(self.projects_container, "home_accounting")

    def tearDown(self):
        self._tmp.cleanup()


# ---------------------------------------------------------------------------
# 1. Пути и workspace (фолбэк-логика)
# ---------------------------------------------------------------------------

class TestWorkspacePaths(_WorkspaceCase):
    """projects_dir / workspace_root / projects_file_path."""

    def test_projects_dir_standard_layout(self):
        """<ws>/projects/<proj> -> контейнер = <ws>/projects."""
        self.assertEqual(
            os.path.abspath(projects.projects_dir(self.root)),
            os.path.abspath(self.projects_container),
        )

    def test_workspace_root_standard_layout(self):
        """<ws>/projects/<proj> -> workspace_root = <ws>."""
        self.assertEqual(
            os.path.abspath(projects.workspace_root(self.root)),
            os.path.abspath(self.ws),
        )

    def test_projects_dir_fallback_subdir(self):
        """Фолбэк: <root>/projects, если родитель не 'projects'."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_project_dir(tmp, "nga")
            os.makedirs(os.path.join(root, "projects"), exist_ok=True)
            self.assertEqual(
                os.path.abspath(projects.projects_dir(root)),
                os.path.abspath(os.path.join(root, "projects")),
            )

    def test_projects_dir_fallback_root(self):
        """Полный фолбэк: контейнер = сам root."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_project_dir(tmp, "nga")
            # Нет <root>/projects, и родитель не 'projects'
            self.assertEqual(
                os.path.abspath(projects.projects_dir(root)),
                os.path.abspath(root),
            )

    def test_workspace_root_fallback_returns_root(self):
        """Если projects_dir == root — workspace_root тоже root."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_project_dir(tmp, "nga")
            self.assertEqual(
                os.path.abspath(projects.workspace_root(root)),
                os.path.abspath(root),
            )

    def test_projects_file_path(self):
        """projects_file_path = <workspace>/projects.json."""
        expected = os.path.join(self.ws, "projects.json")
        self.assertEqual(
            os.path.abspath(projects.projects_file_path(self.root)),
            os.path.abspath(expected),
        )


# ---------------------------------------------------------------------------
# 2. Модель
# ---------------------------------------------------------------------------

class TestModel(unittest.TestCase):
    """Project / ProjectsFile: to_dict / from_dict / abs_path."""

    def test_project_roundtrip(self):
        p = projects.Project(name="x", path="projects/x", is_root=False)
        self.assertEqual(projects.Project.from_dict(p.to_dict()), p)

    def test_project_from_dict_defaults(self):
        """from_dict терпит отсутствующие поля и приводит типы."""
        p = projects.Project.from_dict({})
        self.assertEqual(p.name, "")
        self.assertEqual(p.path, "")
        self.assertFalse(p.is_root)

    def test_project_from_dict_root_truthy(self):
        """is_root: любое truthy -> True."""
        self.assertTrue(projects.Project.from_dict({"is_root": 1}).is_root)
        self.assertTrue(projects.Project.from_dict({"is_root": "yes"}).is_root)

    def test_project_abs_path(self):
        with tempfile.TemporaryDirectory() as ws:
            os.makedirs(os.path.join(ws, "projects", "x"), exist_ok=True)
            root = os.path.join(ws, "projects", "x")
            p = projects.Project(name="x", path="projects/x")
            self.assertEqual(
                os.path.normpath(p.abs_path(root)),
                os.path.normpath(root),
            )

    def test_projects_file_to_dict(self):
        pf = projects.ProjectsFile(
            projects=[projects.Project("a", "projects/a")], version=2,
        )
        d = pf.to_dict()
        self.assertEqual(d["version"], 2)
        self.assertEqual(d["projects"][0]["name"], "a")


# ---------------------------------------------------------------------------
# 3. load / save
# ---------------------------------------------------------------------------

class TestLoadSave(_WorkspaceCase):
    """load / save: дефолты, битые файлы, атомарность, round-trip."""

    def test_load_without_file_returns_default_root(self):
        """Нет projects.json -> дефолт с одним is_root."""
        data = projects.load(self.root)
        self.assertEqual(len(data.projects), 1)
        self.assertTrue(data.projects[0].is_root)

    def test_load_malformed_json_returns_default(self):
        Path(projects.projects_file_path(self.root)).write_text("{bad", encoding="utf-8")
        data = projects.load(self.root)
        self.assertEqual(len(data.projects), 1)
        self.assertTrue(data.projects[0].is_root)

    def test_load_non_list_projects_returns_default(self):
        path = projects.projects_file_path(self.root)
        Path(path).write_text(json.dumps({"projects": "nope"}), encoding="utf-8")
        data = projects.load(self.root)
        self.assertEqual(len(data.projects), 1)

    def test_load_skips_non_dict_items(self):
        path = projects.projects_file_path(self.root)
        payload = {"version": 1, "projects": [
            "string", 123, {"name": "ok", "path": "projects/ok"},
        ]}
        Path(path).write_text(json.dumps(payload), encoding="utf-8")
        data = projects.load(self.root)
        names = [p.name for p in data.projects]
        self.assertIn("ok", names)
        self.assertNotIn("string", names)

    def test_load_deduplicates_root(self):
        """Второй is_root в файле игнорируется."""
        path = projects.projects_file_path(self.root)
        payload = {"version": 1, "projects": [
            {"name": "a", "path": "projects/a", "is_root": True},
            {"name": "b", "path": "projects/b", "is_root": True},
        ]}
        Path(path).write_text(json.dumps(payload), encoding="utf-8")
        data = projects.load(self.root)
        roots = [p for p in data.projects if p.is_root]
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0].name, "a")

    def test_load_inserts_root_if_missing(self):
        """Если нет is_root — корень вставляется в начало."""
        path = projects.projects_file_path(self.root)
        Path(path).write_text(json.dumps({"projects": [
            {"name": "a", "path": "projects/a"},
        ]}), encoding="utf-8")
        data = projects.load(self.root)
        self.assertTrue(data.projects[0].is_root)

    def test_save_and_load_roundtrip(self):
        """save -> load -> те же имена."""
        data = projects.ProjectsFile(projects=[
            projects.Project("root", "projects/nearly_git_agent", True),
            projects.Project("other", "projects/home_accounting"),
        ])
        projects.save(self.root, data)
        loaded = projects.load(self.root)
        self.assertEqual(
            [p.name for p in loaded.projects],
            ["root", "other"],
        )

    def test_save_leaves_no_tmp_file(self):
        """Атомарная запись: .tmp не остаётся."""
        data = projects.ProjectsFile(projects=[projects.Project("x", "projects/x")])
        projects.save(self.root, data)
        path = projects.projects_file_path(self.root)
        self.assertFalse(os.path.exists(path + ".tmp"))
        self.assertTrue(os.path.isfile(path))

    def test_save_writes_trailing_newline(self):
        data = projects.ProjectsFile(projects=[projects.Project("x", "projects/x")])
        projects.save(self.root, data)
        text = Path(projects.projects_file_path(self.root)).read_text(encoding="utf-8")
        self.assertTrue(text.endswith("\n"))

    def test_save_normalizes_abs_path_to_relative(self):
        """Абсолютный путь при save превращается в относительный."""
        data = projects.ProjectsFile(projects=[
            projects.Project("x", os.path.join(self.projects_container, "x")),
        ])
        projects.save(self.root, data)
        loaded = projects.load(self.root)
        x = [p for p in loaded.projects if p.name == "x"][0]
        self.assertFalse(os.path.isabs(x.path))
        self.assertIn("projects/", x.path.replace("\\", "/"))


# ---------------------------------------------------------------------------
# 4. scan
# ---------------------------------------------------------------------------

class TestScan(_WorkspaceCase):
    """scan: .git-маркер, skip-каталоги, исключение корня."""

    def test_scan_finds_git_project(self):
        found = projects.scan(self.root)
        names = {p.name for p in found}
        self.assertIn("home_accounting", names)

    def test_scan_excludes_root(self):
        found = projects.scan(self.root)
        names = {p.name for p in found}
        self.assertNotIn("nearly_git_agent", names)

    def test_scan_skips_dir_without_git(self):
        _make_project_dir(self.projects_container, "no_git", with_git=False)
        found = projects.scan(self.root)
        self.assertNotIn("no_git", {p.name for p in found})

    def test_scan_skips_skip_dirs(self):
        os.makedirs(os.path.join(self.projects_container, "__pycache__"), exist_ok=True)
        found = projects.scan(self.root)
        self.assertNotIn("__pycache__", {p.name for p in found})

    def test_scan_nonexistent_container_returns_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_project_dir(tmp, "nga")
            # root/projects отсутствует и родитель не projects — контейнер = root
            # (пустой, без .git) -> []
            found = projects.scan(root)
            self.assertEqual(found, [])

    def test_scan_all_are_not_root(self):
        found = projects.scan(self.root)
        self.assertTrue(all(not p.is_root for p in found))


# ---------------------------------------------------------------------------
# 5. merge
# ---------------------------------------------------------------------------

class TestMerge(_WorkspaceCase):
    """merge: добавление новых, отсутствие дублей, учёт корзины."""

    def test_merge_adds_new_project(self):
        existing = projects.ProjectsFile(projects=[
            projects.Project("root", "projects/nearly_git_agent", True),
        ])
        merged = projects.merge(self.root, existing)
        names = {p.name for p in merged.projects}
        self.assertIn("home_accounting", names)

    def test_merge_no_duplicates_by_abs_path(self):
        existing = projects.merge(self.root, projects.load(self.root))
        again = projects.merge(self.root, existing)
        self.assertEqual(len(existing.projects), len(again.projects))

    def test_merge_preserves_existing_root(self):
        existing = projects.load(self.root)
        merged = projects.merge(self.root, existing)
        self.assertTrue(any(p.is_root for p in merged.projects))

    def test_merge_skips_trashed(self):
        """Проект в корзине не возвращается автосканом."""
        existing = projects.load(self.root)
        existing = projects.merge(self.root, existing)
        projects.save(self.root, existing)
        with redirect_stdout(io.StringIO()):
            entry = projects.trash_project(self.root, existing, "home_accounting")
        self.assertIsNotNone(entry)
        merged = projects.merge(self.root, existing)
        names = {p.name for p in merged.projects}
        self.assertNotIn("home_accounting", names)


# ---------------------------------------------------------------------------
# 6. add / remove / find
# ---------------------------------------------------------------------------

class TestAddRemoveFind(_WorkspaceCase):
    """add / remove / find: валидация, дубли, защита корня."""

    def test_add_existing_dir_with_git(self):
        _make_project_dir(self.projects_container, "fresh")
        data = projects.load(self.root)
        with redirect_stdout(io.StringIO()):
            proj = projects.add(self.root, data, "fresh", "projects/fresh")
        self.assertEqual(proj.name, "fresh")
        self.assertFalse(proj.is_root)
        self.assertTrue(any(p.name == "fresh" for p in data.projects))

    def test_add_empty_path_raises(self):
        data = projects.load(self.root)
        with self.assertRaises(ValueError):
            projects.add(self.root, data, "x", "")

    def test_add_nonexistent_dir_raises(self):
        data = projects.load(self.root)
        with self.assertRaises(ValueError):
            projects.add(self.root, data, "x", "projects/nope_12345")

    def test_add_without_git_raises_project_nogit(self):
        _make_project_dir(self.projects_container, "plain", with_git=False)
        data = projects.load(self.root)
        with self.assertRaises(projects.ProjectNoGitError):
            projects.add(self.root, data, "plain", "projects/plain")

    def test_add_duplicate_raises(self):
        data = projects.load(self.root)
        with redirect_stdout(io.StringIO()):
            projects.add(self.root, data, "home", "projects/home_accounting")
        with self.assertRaises(ValueError):
            projects.add(self.root, data, "home2", "projects/home_accounting")

    def test_add_creates_registry_archive(self):
        _make_project_dir(self.projects_container, "fresh")
        data = projects.load(self.root)
        projects.save(self.root, data)
        with redirect_stdout(io.StringIO()):
            projects.add(self.root, data, "fresh", "projects/fresh")
        archives = os.path.join(self.ws, "archives")
        self.assertTrue(os.path.isdir(archives))
        self.assertTrue(any(f.endswith(".zip") for f in os.listdir(archives)))

    def test_find_by_name(self):
        data = projects.load(self.root)
        self.assertIsNotNone(projects.find(data, data.projects[0].name))

    def test_find_by_path(self):
        data = projects.load(self.root)
        self.assertIsNotNone(projects.find(data, data.projects[0].path))

    def test_find_missing_returns_none(self):
        data = projects.load(self.root)
        self.assertIsNone(projects.find(data, "nonexistent_xyz"))

    def test_remove_regular_project(self):
        _make_project_dir(self.projects_container, "removable")
        data = projects.load(self.root)
        with redirect_stdout(io.StringIO()):
            projects.add(self.root, data, "removable", "projects/removable")
        self.assertTrue(projects.remove(data, "removable"))
        self.assertIsNone(projects.find(data, "removable"))

    def test_remove_root_refused(self):
        data = projects.load(self.root)
        root_name = data.projects[0].name
        self.assertFalse(projects.remove(data, root_name))

    def test_remove_missing_returns_false(self):
        data = projects.load(self.root)
        self.assertFalse(projects.remove(data, "nonexistent_xyz"))


# ---------------------------------------------------------------------------
# 7. Корзина: trash / restore / purge
# ---------------------------------------------------------------------------

class TestTrashRestorePurge(_WorkspaceCase):
    """trash_project / restore_project / purge_trashed / purge_missing_folders."""

    def _prepared(self):
        data = projects.load(self.root)
        data = projects.merge(self.root, data)
        projects.save(self.root, data)
        return data

    def test_trash_regular_project(self):
        data = self._prepared()
        with redirect_stdout(io.StringIO()):
            entry = projects.trash_project(self.root, data, "home_accounting")
        self.assertIsNotNone(entry)
        self.assertEqual(entry.project.name, "home_accounting")
        self.assertIsNone(projects.find(data, "home_accounting"))
        self.assertTrue(len(projects.load_trash(self.root)) >= 1)

    def test_trash_root_returns_none(self):
        data = self._prepared()
        root_name = data.projects[0].name
        self.assertIsNone(projects.trash_project(self.root, data, root_name))

    def test_trash_missing_returns_none(self):
        data = self._prepared()
        self.assertIsNone(projects.trash_project(self.root, data, "nonexistent_xyz"))

    def test_trash_creates_archive(self):
        data = self._prepared()
        with redirect_stdout(io.StringIO()):
            projects.trash_project(self.root, data, "home_accounting")
        archives = os.path.join(self.ws, "archives")
        self.assertTrue(os.path.isdir(archives))

    def test_restore_brings_back(self):
        data = self._prepared()
        with redirect_stdout(io.StringIO()):
            projects.trash_project(self.root, data, "home_accounting")
        ok, msg = projects.restore_project(self.root, data, "home_accounting")
        self.assertTrue(ok)
        self.assertIsNotNone(projects.find(data, "home_accounting"))
        self.assertEqual(projects.load_trash(self.root), [])

    def test_restore_when_already_active_removes_from_trash(self):
        """Если проект уже в активном списке — просто чистим корзину."""
        data = self._prepared()
        with redirect_stdout(io.StringIO()):
            projects.trash_project(self.root, data, "home_accounting")
        # Вручную возвращаем в активный список (имитация)
        data.projects.append(projects.Project("home_accounting", "projects/home_accounting"))
        ok, msg = projects.restore_project(self.root, data, "home_accounting")
        self.assertTrue(ok)
        self.assertIn("уже", msg.lower())

    def test_restore_missing_folder_fails(self):
        data = self._prepared()
        with redirect_stdout(io.StringIO()):
            projects.trash_project(self.root, data, "home_accounting")
        # Удаляем папку с диска
        shutil.rmtree(self.other)
        ok, msg = projects.restore_project(self.root, data, "home_accounting")
        self.assertFalse(ok)

    def test_restore_unknown_returns_false(self):
        data = self._prepared()
        ok, msg = projects.restore_project(self.root, data, "nonexistent_xyz")
        self.assertFalse(ok)

    def test_purge_trashed(self):
        data = self._prepared()
        with redirect_stdout(io.StringIO()):
            projects.trash_project(self.root, data, "home_accounting")
        self.assertTrue(projects.purge_trashed(self.root, "home_accounting"))
        self.assertEqual(projects.load_trash(self.root), [])

    def test_purge_trashed_missing_returns_false(self):
        self.assertFalse(projects.purge_trashed(self.root, "nonexistent_xyz"))

    def test_purge_missing_folders(self):
        data = self._prepared()
        with redirect_stdout(io.StringIO()):
            projects.trash_project(self.root, data, "home_accounting")
        shutil.rmtree(self.other)
        removed = projects.purge_missing_folders(self.root)
        self.assertEqual(removed, 1)


# ---------------------------------------------------------------------------
# 8. archive_registry
# ---------------------------------------------------------------------------

class TestArchiveRegistry(_WorkspaceCase):
    """archive_registry: zip + manifest."""

    def test_returns_false_without_registry(self):
        self.assertFalse(projects.archive_registry(self.root))

    def test_creates_zip_with_manifest(self):
        projects.save(self.root, projects.load(self.root))
        with redirect_stdout(io.StringIO()):
            ok = projects.archive_registry(self.root)
        self.assertTrue(ok)
        archives = os.path.join(self.ws, "archives")
        zips = [f for f in os.listdir(archives) if f.endswith(".zip")]
        self.assertEqual(len(zips), 1)
        with zipfile.ZipFile(os.path.join(archives, zips[0])) as zf:
            names = set(zf.namelist())
        self.assertIn("projects.json", names)
        self.assertIn("manifest.json", names)


# ---------------------------------------------------------------------------
# 9. ensure_git_dir
# ---------------------------------------------------------------------------

class TestEnsureGitDir(unittest.TestCase):
    """ensure_git_dir: создание маркера .git."""

    def test_creates_git_if_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(projects.ensure_git_dir(tmp))
            self.assertTrue(os.path.isdir(os.path.join(tmp, ".git")))

    def test_existing_git_returns_true(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, ".git"))
            self.assertTrue(projects.ensure_git_dir(tmp))

    def test_existing_file_named_git_returns_true(self):
        """Если .git — файл, os.path.exists вернёт True."""
        with tempfile.TemporaryDirectory() as tmp:
            Path(os.path.join(tmp, ".git")).write_text("gitdir: ...", encoding="utf-8")
            self.assertTrue(projects.ensure_git_dir(tmp))


if __name__ == '__main__':
    unittest.main()