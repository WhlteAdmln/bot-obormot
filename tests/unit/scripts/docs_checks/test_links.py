# Copyright (c) 2026 Nikolai Zelensky
"""Tests for Markdown link checks."""

from __future__ import annotations

from typing import TYPE_CHECKING

from scripts.docs_checks.links import check_markdown_links

if TYPE_CHECKING:
    from pathlib import Path


def test_accepts_links_to_existing_files_and_anchors(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        '[Guide](guide.md#intro-déjà-vu)\n<a href="#top">up</a>\n<a id="top"></a>\n',
        encoding="utf-8",
    )
    (tmp_path / "guide.md").write_text("## Intro: déjà vu\n", encoding="utf-8")
    expected_empty: list[str] = []

    errors = check_markdown_links(tmp_path)

    assert errors == expected_empty, "valid links and anchors must pass"


def test_reports_a_link_to_a_missing_file(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "Text\n\n[Lost](docs/missing%20page.md)\n", encoding="utf-8"
    )
    expected = ["README.md:3: broken link 'docs/missing%20page.md'"]

    errors = check_markdown_links(tmp_path)

    assert errors == expected, "a link to a missing file must be reported"


def test_reports_a_link_to_a_missing_anchor(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "[Wrong](guide.md#nowhere-9)\n", encoding="utf-8"
    )
    (tmp_path / "guide.md").write_text("## Somewhere\n", encoding="utf-8")
    expected = ["README.md:1: missing anchor '#nowhere-9' in 'guide.md'"]

    errors = check_markdown_links(tmp_path)

    assert errors == expected, "a link to a missing anchor must be reported"


def test_ignores_links_inside_code(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "`[ghost](ghost.md)`\n```\n[spook](spook.md)\n```\n", encoding="utf-8"
    )
    expected_empty: list[str] = []

    errors = check_markdown_links(tmp_path)

    assert errors == expected_empty, "links inside code must not be checked"


def test_accepts_an_anchor_to_a_heading_with_closing_hashes(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("[Go](guide.md#ready-2-go)\n", encoding="utf-8")
    (tmp_path / "guide.md").write_text("### Ready 2 go ###  \n", encoding="utf-8")
    expected_empty: list[str] = []

    errors = check_markdown_links(tmp_path)

    assert errors == expected_empty, "closing hashes are not part of the anchor"


def test_accepts_an_anchor_with_an_underscore(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "[Key](setup.md#llm_api_key)\n", encoding="utf-8"
    )
    (tmp_path / "setup.md").write_text("## LLM_API_KEY\n", encoding="utf-8")
    expected_empty: list[str] = []

    errors = check_markdown_links(tmp_path)

    assert errors == expected_empty, (
        "an underscore inside a word must stay in the anchor"
    )


def test_accepts_an_anchor_to_a_heading_with_underscore_emphasis(
    tmp_path: Path,
) -> None:
    (tmp_path / "README.md").write_text(
        "[Fast](setup.md#quick-start)\n", encoding="utf-8"
    )
    (tmp_path / "setup.md").write_text("## _Quick_ start\n", encoding="utf-8")
    expected_empty: list[str] = []

    errors = check_markdown_links(tmp_path)

    assert errors == expected_empty, "emphasis underscores must not stay in the anchor"
