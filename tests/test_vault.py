# -*- coding: utf-8 -*-
"""Тесты для модуля core.vault."""

import os
import re
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import vault


# ---------------------------------------------------------------------------
# Утилиты
# ---------------------------------------------------------------------------

class _VaultCase(unittest.TestCase):
    """Базовый класс: временный project_root + VaultManager."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.project_root = self._tmp.name
        self.vm = vault.VaultManager(self.project_root)
        self.vault_root = self.vm.vault_root

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, rel_path: str, text: str) -> str:
        """Записать файл в vault/ (создавая подкаталоги)."""
        full = os.path.join(self.vault_root, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)
        return full


# ---------------------------------------------------------------------------
# 1. split_front_matter / merge_front_matter
# ---------------------------------------------------------------------------

class TestFrontMatter(unittest.TestCase):
    """split_front_matter / merge_front_matter."""

    def test_split_with_fm(self):
        text = "---\nid: abc\ntitle: T\n---\nbody line\n"
        meta, body = vault.split_front_matter(text)
        self.assertEqual(meta, {"id": "abc", "title": "T"})
        self.assertEqual(body, "body line\n")

    def test_split_without_fm_returns_all_as_body(self):
        text = "just body\n"
        meta, body = vault.split_front_matter(text)
        self.assertEqual(meta, {})
        self.assertEqual(body, text)

    def test_split_strips_quotes(self):
        text = '---\ntitle: "Quoted"\nname: \'Single\'\n---\n'
        meta, _ = vault.split_front_matter(text)
        self.assertEqual(meta["title"], "Quoted")
        self.assertEqual(meta["name"], "Single")

    def test_split_skips_comments_and_blank_lines(self):
        text = "---\n# comment\nid: x\n\nother: y\n---\n"
        meta, _ = vault.split_front_matter(text)
        self.assertEqual(meta, {"id": "x", "other": "y"})

    def test_split_value_with_colons(self):
        """Значение может содержать ':' — режем только по первому."""
        text = "---\nurl: http://example.com/x\n---\n"
        meta, _ = vault.split_front_matter(text)
        self.assertEqual(meta["url"], "http://example.com/x")

    def test_split_line_without_colon_ignored(self):
        text = "---\nid: x\nnot-a-pair\n---\n"
        meta, _ = vault.split_front_matter(text)
        self.assertEqual(meta, {"id": "x"})

    def test_split_empty_fm(self):
        text = "---\n\n---\nbody"
        meta, body = vault.split_front_matter(text)
        self.assertEqual(meta, {})
        self.assertEqual(body, "body")

    def test_merge_roundtrip(self):
        meta = {"id": "abc", "title": "T"}
        merged = vault.merge_front_matter(meta, "body\n")
        meta2, body2 = vault.split_front_matter(merged)
        self.assertEqual(meta2, meta)
        self.assertEqual(body2, "body\n")

    def test_merge_strips_leading_newlines_in_body(self):
        merged = vault.merge_front_matter({"id": "x"}, "\n\nbody")
        self.assertTrue(merged.endswith("body"))

    def test_parse_and_build_helpers(self):
        """_parse_front_matter / _build_front_matter — обратная совместимость."""
        text = vault._build_front_matter({"id": "x", "title": "T"})
        self.assertTrue(text.startswith("---\n"))
        self.assertEqual(vault._parse_front_matter(text), {"id": "x", "title": "T"})


# ---------------------------------------------------------------------------
# 2. VaultManager.__init__ / _ensure_dirs
# ---------------------------------------------------------------------------

class TestInit(_VaultCase):
    """Создание подкаталогов vault/."""

    def test_creates_vault_root(self):
        self.assertTrue(os.path.isdir(self.vault_root))

    def test_creates_expected_subdirs(self):
        for sd in ("instructions", "schemas", "plans", "commands", "capsules"):
            self.assertTrue(
                os.path.isdir(os.path.join(self.vault_root, sd)),
                f"нет подкаталога {sd}",
            )

    def test_idempotent_init(self):
        """Повторная инициализация не падает."""
        vault.VaultManager(self.project_root)


# ---------------------------------------------------------------------------
# 3. list_items
# ---------------------------------------------------------------------------

class TestListItems(_VaultCase):
    """list_items: дефолты, фильтры, сортировка, пропуск мусора."""

    def test_empty_vault_returns_empty(self):
        self.assertEqual(self.vm.list_items(), [])

    def test_uses_fm_fields(self):
        self._write("instructions/a.md",
                    "---\nid: abc123\ntitle: MyTitle\ntype: rule\n"
                    "source: src\nstatus: archived\n---\nbody\n")
        items = self.vm.list_items()
        self.assertEqual(len(items), 1)
        it = items[0]
        self.assertEqual(it.id, "abc123")
        self.assertEqual(it.title, "MyTitle")
        self.assertEqual(it.type, "rule")
        self.assertEqual(it.source, "src")
        self.assertEqual(it.status, "archived")
        self.assertEqual(it.rel_path, os.path.join("instructions", "a.md"))

    def test_defaults_when_no_fm(self):
        """Без FM: id — 8 hex, title — имя файла, type — имя каталога."""
        self._write("schemas/note.md", "body only\n")
        it = self.vm.list_items()[0]
        self.assertEqual(len(it.id), 8)
        self.assertTrue(re.fullmatch(r"[0-9a-f]+", it.id))
        self.assertEqual(it.title, "note")
        self.assertEqual(it.type, "schemas")
        self.assertEqual(it.source, "NGA")
        self.assertEqual(it.status, "active")

    def test_modified_format(self):
        self._write("plans/x.md", "body")
        it = self.vm.list_items()[0]
        # формат %Y-%m-%dT%H:%M
        datetime.strptime(it.modified, "%Y-%m-%dT%H:%M")

    def test_filters_by_type(self):
        self._write("instructions/a.md", "---\ntype: rule\n---\n")
        self._write("schemas/b.md", "---\ntype: schema\n---\n")
        rules = self.vm.list_items(content_type="rule")
        self.assertEqual([i.title for i in rules], ["a"])

    def test_all_type_returns_everything(self):
        self._write("instructions/a.md", "---\ntype: rule\n---\n")
        self._write("schemas/b.md", "---\ntype: schema\n---\n")
        self.assertEqual(len(self.vm.list_items(content_type="Все")), 2)

    def test_search_case_insensitive_in_title(self):
        self._write("instructions/a.md", "---\ntitle: Important\n---\n")
        self._write("instructions/b.md", "---\ntitle: other\n---\n")
        found = self.vm.list_items(search="IMPORT")
        self.assertEqual([i.title for i in found], ["Important"])

    def test_skips_unsupported_extensions(self):
        self._write("instructions/a.md", "x")
        self._write("instructions/b.py", "x")
        self._write("instructions/c.bin", "x")
        self._write("instructions/d.json", "{}")
        self._write("instructions/e.txt", "x")
        names = {os.path.basename(i.full_path) for i in self.vm.list_items()}
        self.assertEqual(names, {"a.md", "d.json", "e.txt"})

    def test_sorted_by_modified_desc(self):
        import time
        self._write("instructions/old.md", "old")
        time.sleep(0.01)
        self._write("instructions/new.md", "new")
        items = self.vm.list_items()
        self.assertEqual(os.path.basename(items[0].full_path), "new.md")

    def test_recursive_walk(self):
        self._write("instructions/sub/deep.md", "body")
        items = self.vm.list_items()
        self.assertEqual(len(items), 1)
        self.assertIn(os.path.join("instructions", "sub", "deep.md"),
                      items[0].rel_path)


# ---------------------------------------------------------------------------
# 4. get_types
# ---------------------------------------------------------------------------

class TestGetTypes(_VaultCase):
    """get_types: уникальные типы, fallback на каталог, sorted."""

    def test_empty_returns_empty(self):
        self.assertEqual(self.vm.get_types(), [])

    def test_collects_from_fm(self):
        self._write("a/one.md", "---\ntype: rule\n---\n")
        self._write("b/two.md", "---\ntype: schema\n---\n")
        self.assertEqual(self.vm.get_types(), ["rule", "schema"])

    def test_category_fallback(self):
        self._write("a/one.md", "---\ncategory: cat1\n---\n")
        self.assertEqual(self.vm.get_types(), ["cat1"])

    def test_dir_name_fallback(self):
        self._write("instructions/one.md", "no fm")
        self.assertEqual(self.vm.get_types(), ["instructions"])

    def test_sorted_output(self):
        self._write("x/a.md", "---\ntype: zebra\n---\n")
        self._write("x/b.md", "---\ntype: alpha\n---\n")
        self.assertEqual(self.vm.get_types(), ["alpha", "zebra"])

    def test_unique(self):
        self._write("a/a.md", "---\ntype: rule\n---\n")
        self._write("a/b.md", "---\ntype: rule\n---\n")
        self.assertEqual(self.vm.get_types(), ["rule"])


# ---------------------------------------------------------------------------
# 5. create_file
# ---------------------------------------------------------------------------

class TestCreateFile(_VaultCase):
    """create_file: id, FM, тело, возвращаемый VaultItem."""

    def test_creates_file_on_disk(self):
        item = self.vm.create_file("instructions/x.md", "Title", "rule")
        self.assertTrue(os.path.isfile(item.full_path))
        self.assertEqual(item.rel_path, "instructions/x.md")

    def test_writes_fm_and_body(self):
        item = self.vm.create_file(
            "instructions/x.md", "Title", "rule", body="hello\n",
        )
        text = Path(item.full_path).read_text(encoding="utf-8")
        meta, body = vault.split_front_matter(text)
        self.assertEqual(meta["id"], item.id)
        self.assertEqual(meta["title"], "Title")
        self.assertEqual(meta["category"], "rule")
        self.assertEqual(meta["source"], "NGA")
        self.assertEqual(meta["status"], "active")
        self.assertIn("hello", body)

    def test_id_is_8_hex(self):
        item = self.vm.create_file("instructions/x.md", "T", "rule")
        self.assertEqual(len(item.id), 8)
        self.assertTrue(re.fullmatch(r"[0-9a-f]+", item.id))

    def test_creates_missing_subdir(self):
        item = self.vm.create_file("newdir/x.md", "T", "rule")
        self.assertTrue(os.path.isdir(os.path.dirname(item.full_path)))

    def test_source_param(self):
        item = self.vm.create_file("instructions/x.md", "T", "rule", source="me")
        meta, _ = vault.split_front_matter(Path(item.full_path).read_text(encoding="utf-8"))
        self.assertEqual(meta["source"], "me")
        self.assertEqual(item.source, "me")

    def test_default_body_empty(self):
        item = self.vm.create_file("instructions/x.md", "T", "rule")
        text = Path(item.full_path).read_text(encoding="utf-8")
        meta, body = vault.split_front_matter(text)
        self.assertEqual(meta["id"], item.id)
        self.assertEqual(body, "")


# ---------------------------------------------------------------------------
# 6. create_empty
# ---------------------------------------------------------------------------

class TestCreateEmpty(_VaultCase):
    """create_empty: sanitize имени, untitled, коллизии."""

    def test_basic(self):
        item = self.vm.create_empty("instructions", "My Note")
        self.assertTrue(os.path.isfile(item.full_path))
        self.assertEqual(item.rel_path, "instructions/my_note.md")
        self.assertEqual(item.title, "My Note")

    def test_body_starts_with_heading(self):
        item = self.vm.create_empty("plans", "Plan A")
        text = Path(item.full_path).read_text(encoding="utf-8")
        self.assertIn("# Plan A", text)

    def test_sanitizes_illegal_chars(self):
        item = self.vm.create_empty("instructions", "a/b:c?d*")
        self.assertEqual(item.rel_path, "instructions/a_b_c_d_.md")

    def test_empty_title_becomes_untitled(self):
        # Имя из одних пробелов -> strip -> '' -> fallback 'untitled'
        item = self.vm.create_empty("instructions", "   ")
        self.assertEqual(item.rel_path, "instructions/untitled.md")

    def test_punctuation_only_title_becomes_underscores(self):
        # '???' -> '___' (непустое после замены), fallback не срабатывает
        item = self.vm.create_empty("instructions", "???")
        self.assertEqual(item.rel_path, "instructions/___.md")

    def test_collision_appends_counter(self):
        first = self.vm.create_empty("instructions", "dup")
        second = self.vm.create_empty("instructions", "dup")
        third = self.vm.create_empty("instructions", "dup")
        self.assertEqual(first.rel_path, "instructions/dup.md")
        self.assertEqual(second.rel_path, "instructions/dup_1.md")
        self.assertEqual(third.rel_path, "instructions/dup_2.md")

    def test_category_in_fm(self):
        item = self.vm.create_empty("commands", "Cmd")
        meta, _ = vault.split_front_matter(
            Path(item.full_path).read_text(encoding="utf-8")
        )
        self.assertEqual(meta["category"], "commands")


# ---------------------------------------------------------------------------
# 7. save_content
# ---------------------------------------------------------------------------

class TestSaveContent(_VaultCase):
    """save_content: сохранение тела, сохранение FM, отсутствующий файл."""

    def test_replaces_body_keeps_fm(self):
        item = self.vm.create_file("instructions/x.md", "T", "rule", body="old")
        self.vm.save_content(item.rel_path, "new body")
        text = Path(item.full_path).read_text(encoding="utf-8")
        meta, body = vault.split_front_matter(text)
        self.assertEqual(meta["id"], item.id)
        self.assertEqual(meta["title"], "T")
        self.assertEqual(body, "new body")

    def test_missing_file_is_noop(self):
        # Не должно бросать
        self.vm.save_content("instructions/nope.md", "x")

    def test_overwrites_existing_body(self):
        item = self.vm.create_file("instructions/x.md", "T", "rule", body="first")
        self.vm.save_content(item.rel_path, "second")
        text = Path(item.full_path).read_text(encoding="utf-8")
        _, body = vault.split_front_matter(text)
        self.assertEqual(body, "second")
        self.assertNotIn("first", body)

    def test_preserves_arbitrary_fm_keys(self):
        self._write("instructions/x.md",
                    "---\nid: abc\ntitle: T\ncustom: value\n---\nold\n")
        self.vm.save_content("instructions/x.md", "new")
        meta, body = vault.split_front_matter(
            Path(os.path.join(self.vault_root, "instructions", "x.md"))
            .read_text(encoding="utf-8")
        )
        self.assertEqual(meta.get("custom"), "value")
        self.assertEqual(body, "new")


if __name__ == "__main__":
    unittest.main()