from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tools import build

ROOT = Path(__file__).resolve().parent.parent


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_catalog_and_marketplace_json_parity() -> None:
    catalog = _load_json(ROOT / "catalog.json")
    marketplace = _load_json(ROOT / ".claude-plugin" / "marketplace.json")

    assert marketplace["name"] == catalog["marketplace"]["name"]
    assert marketplace["description"] == catalog["marketplace"]["description"]
    assert marketplace["owner"] == catalog["marketplace"]["owner"]

    cat_plugins = catalog["plugins"]
    mkt_plugins = marketplace["plugins"]
    assert [p["name"] for p in mkt_plugins] == [p["name"] for p in cat_plugins]

    for cat_entry, mkt_entry in zip(cat_plugins, mkt_plugins, strict=True):
        assert mkt_entry["description"] == cat_entry["description"]
        if cat_entry["kind"] in {"skills", "mcp"}:
            assert mkt_entry["source"] == f"./plugins/{cat_entry['name']}"
        else:
            assert mkt_entry["source"] == cat_entry["source"]


def test_security_pin_governance_ellmos_lock_master() -> None:
    catalog = _load_json(ROOT / "catalog.json")
    marketplace = _load_json(ROOT / ".claude-plugin" / "marketplace.json")

    cat_lock = next(p for p in catalog["plugins"] if p["name"] == "ellmos-lock-master")
    mkt_lock = next(p for p in marketplace["plugins"] if p["name"] == "ellmos-lock-master")

    for entry in (cat_lock, mkt_lock):
        src = entry["source"]
        assert src["source"] == "github"
        assert src["repo"] == "open201miles/lock-master"
        assert src["ref"].startswith("v")
        assert re.fullmatch(r"[0-9a-f]{40}", src["sha"])


def test_generated_skill_plugins_integrity() -> None:
    catalog = _load_json(ROOT / "catalog.json")
    skill_entries = [p for p in catalog["plugins"] if p["kind"] == "skills"]
    assert skill_entries

    for entry in skill_entries:
        plugin_dir = ROOT / "plugins" / entry["name"]
        assert plugin_dir.is_dir(), f"missing plugin dir: {plugin_dir}"

        manifest = _load_json(plugin_dir / ".claude-plugin" / "plugin.json")
        assert manifest["name"] == entry["name"]
        assert manifest["version"] == entry["version"]
        assert manifest["license"] == "MIT"

        assert (plugin_dir / "README.md").is_file()
        assert (plugin_dir / "LICENSE").is_file()

        source_meta = _load_json(plugin_dir / "SOURCE.json")
        assert source_meta["skills_repo"] == catalog["skills_repo"]
        assert source_meta["skills"] == [{k: v for k, v in s.items() if k != "replace"} for s in entry["skills"]]

        for skill in entry["skills"]:
            skill_name = skill.get("name") or Path(skill["src"]).name
            skill_md = plugin_dir / "skills" / skill_name / "SKILL.md"
            assert skill_md.is_file(), f"missing SKILL.md: {skill_md}"
            meta, _body = build.split_frontmatter(skill_md.read_text(encoding="utf-8"))
            assert meta["name"] == skill_name
            assert 1 <= len(str(meta["description"])) <= 1024
            assert meta["license"] == "MIT"
            header = skill_md.read_text(encoding="utf-8").split("---\n")[1].splitlines()
            assert all(re.fullmatch(r'metadata:|( {2})?[a-z][a-z0-9-]*: "[^"\\\\]*"', line) for line in header), header


def test_claude_directory_plugins_file_types() -> None:
    catalog = _load_json(ROOT / "catalog.json")
    for entry in catalog["plugins"]:
        if entry["kind"] != "skills":
            continue
        compat_dir = str(entry.get("compatibility", {}).get("claude_directory", ""))
        if compat_dir.startswith("not submitted"):
            continue
        build.check_directory_types(ROOT / "plugins" / entry["name"])


def test_frontmatter_the_directory_refuses_stops_the_build(tmp_path: Path) -> None:
    assert build.plain_frontmatter({"name": "a", "metadata": {"mile201-x": 'say "b": c'}}) == (
        '---\nname: "a"\nmetadata:\n  mile201-x: "say \'b\': c"\n---\n\n')
    for front in ({"201miles-x": "a"}, {"metadata": {"201miles-x": "a"}}, {"name": "a\nb"}):
        with pytest.raises(ValueError, match="directory refuses"):
            build.plain_frontmatter(front)
    (tmp_path / "a.md").write_text("never run `curl|sh` pipes", encoding="utf-8")
    with pytest.raises(SystemExit, match="download-and-run"):
        build.check_directory_types(tmp_path)


def test_build_helpers_split_frontmatter_and_directory_types(tmp_path: Path) -> None:
    meta, body = build.split_frontmatter("---\nname: demo\ndescription: test\n---\n\n# Body\n")
    assert meta == {"name": "demo", "description": "test"}
    assert body.strip() == "# Body"

    with pytest.raises(ValueError, match="no frontmatter"):
        build.split_frontmatter("# Plain markdown without frontmatter\n")

    clean_plugin = tmp_path / "clean-plugin"
    clean_plugin.mkdir()
    (clean_plugin / "README.md").write_text("# Clean\n", encoding="utf-8")
    (clean_plugin / "LICENSE").write_text("MIT\n", encoding="utf-8")
    build.check_directory_types(clean_plugin)

    bad_plugin = tmp_path / "bad-plugin"
    bad_plugin.mkdir()
    (bad_plugin / "run.sh").write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="files the Claude directory refuses"):
        build.check_directory_types(bad_plugin)


def test_directory_icon_lives_in_claude_plugin_and_banner_lines_are_dropped(tmp_path: Path) -> None:
    out = tmp_path / "plug"
    (out / "assets").mkdir(parents=True)
    (out / "assets" / "icon.png").write_bytes(b"old")  # leftover of an older build
    fields = build.directory_fields("201miles-decision-kit", out)
    assert fields["icon"] == "./.claude-plugin/icon.png"
    assert (out / ".claude-plugin" / "icon.png").is_file()
    assert not (out / "assets").exists()

    src = tmp_path / "skill"
    (src / "EN").mkdir(parents=True)
    (src / "SKILL.en.md").write_text("---\nname: demo\ndescription: d\n---\n\nbody\n", encoding="utf-8")
    (src / "EN" / "README.md").write_text(
        '# Demo\n\n<img src="../banner.png" width="100%" alt="demo banner">\n\ntext\n', encoding="utf-8")
    dst = tmp_path / "out" / "demo"
    build.convert_skill(src, dst, "demo", "note", "open201miles/skills@x:demo")
    readme = (dst / "EN" / "README.md").read_text(encoding="utf-8")
    assert "banner" not in readme and "text" in readme


def test_an_icon_next_to_a_text_that_names_an_image_stops_the_build(tmp_path: Path) -> None:
    (tmp_path / "icon.png").write_bytes(b"x")
    (tmp_path / "SKILL.md").write_text("no image named\n", encoding="utf-8")
    build.check_directory_types(tmp_path)
    (tmp_path / "SKILL.md").write_text("put it under `assets/banner.png`\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="names image files in SKILL.md"):
        build.check_directory_types(tmp_path)


def test_old_plugin_names_lead_to_the_new_ones() -> None:
    marketplace = _load_json(ROOT / ".claude-plugin" / "marketplace.json")
    names = {p["name"] for p in marketplace["plugins"]}
    skills = ("dev-quality", "decision-kit", "mermaid-lint")
    assert marketplace["renames"] == {f"ellmos-{n}": f"201miles-{n}" for n in skills}
    assert set(marketplace["renames"].values()) <= names


def test_built_plugins_have_no_assets_folder_and_no_banner_references() -> None:
    for plugin in (ROOT / "plugins").iterdir():
        assert not (plugin / "assets").exists(), f"{plugin.name}: icon belongs in .claude-plugin/"
        manifest = _load_json(plugin / ".claude-plugin" / "plugin.json")
        if "icon" in manifest:
            assert manifest["icon"] == "./.claude-plugin/icon.png"
            assert (plugin / ".claude-plugin" / "icon.png").is_file()
        for md in plugin.rglob("*.md"):
            assert not re.search(r"<img [^>]*banner", md.read_text(encoding="utf-8"), re.I), (
                f"banner image in {md.relative_to(ROOT)}")


def test_skills_at_extracts_the_pinned_commit(tmp_path: Path) -> None:
    import subprocess

    repo = tmp_path / "skills"
    skill = repo / "skills" / "x" / "demo"
    skill.mkdir(parents=True)

    def git(*args: str) -> str:
        env = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", "-C", str(repo), *env, *args], capture_output=True, text=True, check=True).stdout

    git("init", "-q")
    (skill / "SKILL.md").write_text("old\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "old")
    old = git("rev-parse", "HEAD").strip()
    (skill / "SKILL.md").write_text("new\n", encoding="utf-8")
    (skill / "run.py").write_text("print(1)\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "new")

    dest = tmp_path / "out"
    short = build.skills_at(repo, old[:8], ["skills/x/demo"], dest)
    assert old.startswith(short)
    assert (dest / "skills" / "x" / "demo" / "SKILL.md").read_text(encoding="utf-8") == "old\n"
    assert not (dest / "skills" / "x" / "demo" / "run.py").exists()
