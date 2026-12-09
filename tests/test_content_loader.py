"""Unit tests for utils.content_loader."""

from pathlib import Path

from utils import content_loader


class TestTitleHelpers:
    def test_frontmatter_title_unquoted_and_quoted(self):
        unquoted = "---\ntitle: Basic Integration\ncourse: cal2\n---\n# Heading\n"
        single_quoted = "---\ntitle: 'Substitution Rule'\n---\n"
        double_quoted = '---\ntitle: "Integration by Parts"\n---\n'

        assert content_loader._frontmatter_title(unquoted) == "Basic Integration"
        assert content_loader._frontmatter_title(single_quoted) == "Substitution Rule"
        assert content_loader._frontmatter_title(double_quoted) == "Integration by Parts"

    def test_frontmatter_title_returns_none_when_missing(self):
        assert content_loader._frontmatter_title("# Only Heading\nBody") is None
        assert content_loader._frontmatter_title("---\ncourse: cal2\n---\n# Heading\n") is None

    def test_heading_title_extracts_and_deduplicates_numbering(self):
        assert content_loader._heading_title("## 3.6 3.6 Area Between Curves\nText") == "3.6 Area Between Curves"
        assert content_loader._heading_title("# Chapter 1 Limits\nText") == "Chapter 1 Limits"
        assert content_loader._heading_title("Plain paragraph without headings") is None

    def test_display_name_precedence_and_filename_fallback(self):
        with_fm = "---\ntitle: Frontmatter Title\n---\n# Heading Title\n"
        with_heading = "# Heading Title\nBody"
        plain = "Body only"

        assert content_loader._display_name("cal2/ch01/01-test.md", with_fm) == "Frontmatter Title"
        assert content_loader._display_name("cal2/ch01/01-test.md", with_heading) == "Heading Title"
        assert (
            content_loader._display_name("silpakorn-cal1-limits-intro.md", plain)
            == "limits intro"
        )
        assert (
            content_loader._display_name("silpakorn-series-basics.md", plain)
            == "series basics"
        )


class TestListAndLoadLessons:
    def test_list_lessons_discovers_real_lessons_and_excludes_archive_and_scaffolding(self):
        lessons = content_loader.list_lessons()
        filenames = [item["filename"] for item in lessons]

        assert len(lessons) > 0
        assert all({"title", "filename", "text"} <= set(item.keys()) for item in lessons)
        assert all("_archive/" not in name for name in filenames)
        assert all(Path(name).name not in content_loader.NON_LESSONS for name in filenames)

        cal2_indices = [i for i, name in enumerate(filenames) if name.startswith("cal2/")]
        cal1_indices = [i for i, name in enumerate(filenames) if name.startswith("cal1/")]
        assert cal2_indices and cal1_indices
        assert max(cal2_indices) < min(cal1_indices)

        cal2_overview = filenames.index("cal2/00-overview.md")
        cal2_ch01 = filenames.index("cal2/ch01/00-intro.md")
        cal2_sol = filenames.index("cal2/solutions/00-intro.md")
        assert cal2_overview < cal2_ch01 < cal2_sol

    def test_list_lessons_missing_directory_returns_empty_list(self, tmp_path, monkeypatch):
        missing = tmp_path / "does_not_exist"
        monkeypatch.setattr(content_loader, "LESSON_DIR", missing)
        monkeypatch.setattr(content_loader, "ARCHIVE_DIR", missing / "_archive")

        assert content_loader.list_lessons() == []

    def test_list_lessons_custom_directory_ordering_and_exclusions(self, tmp_path, monkeypatch):
        files = {
            "SPEC.md": "# Spec\n",
            "MAPPING.md": "# Mapping\n",
            "_archive/old-lesson.md": "# Archived\n",
            "cal2/00-overview.md": "---\ntitle: Overview\n---\n",
            "cal2/ch02/01-sub.md": "---\ntitle: Substitution\n---\n",
            "cal2/ch01/01-basic.md": "---\ntitle: Basic\n---\n",
            "cal2/solutions/00-intro.md": "---\ntitle: Cal2 Solutions\n---\n",
            "cal1/ch01/00-intro.md": "---\ntitle: Cal1 Intro\n---\n",
            "silpakorn-cal1-cal1_ch2-legacy.md": "# Legacy Cal1\n",
            "silpakorn-ch3-legacy.md": "# Legacy Ch3\n",
            "zzz-misc.md": "Unstructured note",
        }
        for rel, content in files.items():
            full = tmp_path / rel
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(content, encoding="utf-8")

        monkeypatch.setattr(content_loader, "LESSON_DIR", tmp_path)
        monkeypatch.setattr(content_loader, "ARCHIVE_DIR", tmp_path / "_archive")

        lessons = content_loader.list_lessons()
        filenames = [item["filename"] for item in lessons]

        assert filenames == [
            "cal2/00-overview.md",
            "cal2/ch01/01-basic.md",
            "cal2/ch02/01-sub.md",
            "cal2/solutions/00-intro.md",
            "cal1/ch01/00-intro.md",
            "silpakorn-cal1-cal1_ch2-legacy.md",
            "silpakorn-ch3-legacy.md",
            "zzz-misc.md",
        ]
        assert lessons[-1]["title"] == "zzz misc"

    def test_load_lesson_formats_math_spacing(self, tmp_path, monkeypatch):
        sample = tmp_path / "cal2" / "ch01" / "01-sample.md"
        sample.parent.mkdir(parents=True, exist_ok=True)
        sample.write_text("ค่าของ$x^2$เมื่อ$x=2$คือ4", encoding="utf-8")

        monkeypatch.setattr(content_loader, "LESSON_DIR", tmp_path)
        content_loader.load_lesson.clear()
        try:
            rendered = content_loader.load_lesson("cal2/ch01/01-sample.md")
        finally:
            content_loader.load_lesson.clear()

        assert "ค่าของ $x^2$ เมื่อ" in rendered
        assert "$x=2$" in rendered
