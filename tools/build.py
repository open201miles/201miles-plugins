"""Builds the 201miles marketplace from catalog.json.

- Skill plugins (kind "skills") are generated from a local clone of open201miles/skills: the English SKILL.en.md becomes
  SKILL.md, the frontmatter is reduced to the Agent Skills fields (name, description, license, compatibility,
  metadata), banners and other language variants are left out. Nothing in plugins/ is edited by hand.
- External plugins (kind "external") are only listed with their source.
- .claude-plugin/marketplace.json is written from the same catalog.

Usage: python tools/build.py [--skills-repo PATH]   (default: $SKILLS_REPO or ../skills next to this repo)
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SKIP_NAMES = re.compile(r"^(banner\.(png|svg|jpg|webp)|SKILL\.md|SKILL\.[a-z-]+\.md|README_[a-z-]+\.md)$", re.I)
BANNER_LINE = re.compile(r"^\s*<img [^>]*banner[^>]*>\s*$", re.I)
COMPAT_LABELS = {"claude_code": "Claude Code", "claude_directory": "Claude directory (claude.ai, Cowork)",
                 "codex": "Codex", "gemini_antigravity": "Gemini / Antigravity", "kimi": "Kimi",
                 "bach": "mile200 (BACH)", "ocean": "mile201"}
PAGE = "https://open201miles.github.io/plugins.html"


def directory_fields(name: str, out: Path) -> dict:
    """Claude plugin directory fields; the icon is copied from assets/icons/<name>.png to .claude-plugin/icon.png (the
    only place the directory accepts it) when present. A leftover assets/ folder of an older build is removed."""
    fields = {"documentationUrl": f"https://github.com/open201miles/201miles-plugins/tree/main/plugins/{name}",
              "supportUrl": f"{PAGE}#support", "privacyPolicyUrl": f"{PAGE}#privacy"}
    icon = ROOT / "assets" / "icons" / f"{name}.png"
    if icon.is_file():
        (out / ".claude-plugin").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(icon, out / ".claude-plugin" / "icon.png")
        fields = {"icon": "./.claude-plugin/icon.png", **fields}
    shutil.rmtree(out / "assets", ignore_errors=True)
    return fields


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def split_frontmatter(text: str) -> tuple[dict, str]:
    match = re.match(r"^---\n(.*?)\n---\n?(.*)$", text.replace("\r\n", "\n"), re.S)
    if not match:
        raise ValueError("no frontmatter")
    return yaml.safe_load(match.group(1)) or {}, match.group(2)


def plain_frontmatter(front: dict) -> str:
    """One `key: "value"` per line. The Claude directory refuses keys that do not start with a letter and values that
    can be read two ways, so every value is quoted and must not need an escape."""
    lines = []
    for key, value in front.items():
        nested = isinstance(value, dict)
        if nested:
            lines.append(f"{key}:")
        for k, v in (value if nested else {key: value}).items():
            text = str(v).replace('"', "'")
            if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", k) or "\\" in text or "\n" in text:
                raise ValueError(f"frontmatter the directory refuses: {k}: {text[:80]}")
            lines.append(f'{"  " if nested else ""}{k}: "{text}"')
    return "---\n" + "\n".join(lines) + "\n---\n\n"


def convert_skill(src: Path, dst: Path, name: str, compat_note: str, source_ref: str,
                  exclude: tuple[str, ...] = (), replace: dict[str, str] | None = None) -> None:
    main = src / "SKILL.en.md" if (src / "SKILL.en.md").exists() else src / "SKILL.md"
    meta, body = split_frontmatter(main.read_text(encoding="utf-8"))
    description = " ".join(str(meta.get("description", "")).split())
    if not description or len(description) > 1024:
        raise ValueError(f"{src}: description missing or longer than 1024 characters ({len(description)})")
    metadata = {"mile201-source": source_ref, "mile201-version": str(meta.get("version", ""))}
    for key in ("category", "anthropic_compatible", "bach_compatible", "standalone"):
        if key in meta:
            metadata[f"mile201-{key.replace('_', '-')}"] = str(meta[key]).lower()
    needs = [str(item) for items in (meta.get("dependencies") or {}).values() for item in items or []]
    if needs:
        metadata["mile201-dependencies"] = ", ".join(needs)
    front = {"name": name, "description": description, "license": "MIT",
             "compatibility": compat_note[:500], "metadata": metadata}
    body = "\n".join(line for line in body.split("\n") if not BANNER_LINE.match(line)).lstrip("\n")
    for old, new in (replace or {}).items():  # wording the directory refuses, see check_directory_types()
        if old not in body:
            raise ValueError(f"{src}: text to replace not found: {old}")
        body = body.replace(old, new)
    if dst.exists():
        shutil.rmtree(dst)
    for item in src.rglob("*"):
        rel = item.relative_to(src)
        if (item.is_dir() or SKIP_NAMES.match(item.name) or "__pycache__" in rel.parts or "node_modules" in rel.parts
                or rel.parts[0] in exclude):
            continue
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, target)
        if item.suffix.lower() == ".md" and item.name.lower().startswith("readme"):
            # the banner file is left out of the plugin, so the line that embeds it goes too
            lines = target.read_text(encoding="utf-8").split("\n")
            kept = [line for line in lines if not BANNER_LINE.match(line)]
            if len(kept) != len(lines):
                write(target, "\n".join(kept))
    write(dst / "SKILL.md", plain_frontmatter(front) + body)


def compat_section(entry: dict) -> str:
    rows = "\n".join(f"| {COMPAT_LABELS[k]} | {v} |" for k, v in entry.get("compatibility", {}).items())
    return f"## Compatibility\n\n| Platform | Status |\n|---|---|\n{rows}\n\n{entry.get('compatibility_note', '')}\n"


def skills_at(skills_repo: Path, pin: str, paths: list[str], dest: Path) -> str:
    """Extract the skill folders as they were at commit `pin` (catalog key "skills_commit"); returns the short sha.

    A plugin pinned this way keeps its content while other plugins follow the current skills repo. Used for
    201miles-decision-kit: newer decision-draw and decision-briefing ship files the directory refuses."""
    archive = subprocess.run(["git", "-C", str(skills_repo), "archive", "--format=tar", pin, *paths],
                             capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, **({"filter": "data"} if hasattr(tarfile, "data_filter") else {}))
    return subprocess.run(["git", "-C", str(skills_repo), "rev-parse", "--short", pin],
                          capture_output=True, text=True, check=True).stdout.strip()


def build_skill_plugin(entry: dict, skills_repo: Path, commit: str) -> None:
    out = ROOT / "plugins" / entry["name"]
    if entry.get("skills_commit"):
        pinned = Path(tempfile.mkdtemp(prefix="201miles-skills-"))
        try:
            commit = skills_at(skills_repo, entry["skills_commit"], [s["src"] for s in entry["skills"]], pinned)
            return _build_skill_plugin(entry, pinned, commit, out)
        finally:
            shutil.rmtree(pinned, ignore_errors=True)
    _build_skill_plugin(entry, skills_repo, commit, out)


def _build_skill_plugin(entry: dict, skills_repo: Path, commit: str, out: Path) -> None:
    skills_out = out / "skills"
    if skills_out.exists():
        shutil.rmtree(skills_out)
    names = []
    for skill in entry["skills"]:
        src = skills_repo / skill["src"]
        name = skill.get("name") or src.name
        convert_skill(src, skills_out / name, name, entry["compatibility_note"],
                      f"open201miles/skills@{commit}:{skill['src']}", tuple(skill.get("exclude", ())),
                      skill.get("replace"))
        names.append(name)
    manifest = {"name": entry["name"], "description": entry["description"], "version": entry["version"],
                "author": {"name": "open201miles"}, "license": "MIT",
                "homepage": "https://github.com/open201miles/201miles-plugins",
                "repository": "https://github.com/open201miles/201miles-plugins", "keywords": entry["keywords"],
                **directory_fields(entry["name"], out)}
    write(out / ".claude-plugin" / "plugin.json", json.dumps(manifest, indent=2) + "\n")
    skill_list = "\n".join(f"- `{n}`" for n in names)
    examples = "".join(f"{i}. {text}\n" for i, text in enumerate(entry.get("examples", []), 1))
    write(out / "README.md", f"""# {entry['name']}

{entry['description']}

This plugin bundles skills that are maintained in [open201miles/skills](https://github.com/open201miles/skills) and
generated into this folder by `tools/build.py` (source commit `{commit}`). Edit the skills there, not here.

## Skills

{skill_list}

## Examples

{examples}
## Install

```
/plugin marketplace add open201miles/201miles-plugins
/plugin install {entry['name']}@ellmos
```

## Data flow

The plugin consists of instructions (skills) only and runs no hooks or servers. A skill may tell Claude to run a
command it describes; nothing is sent anywhere by the plugin itself. Privacy and support: {PAGE}.

{compat_section(entry)}
## License

MIT
""")
    shutil.copy2(ROOT / "LICENSE", out / "LICENSE")
    # without 'replace': it would carry the wording into the plugin that it takes out of the skill
    origin = [{k: v for k, v in skill.items() if k != "replace"} for skill in entry["skills"]]
    write(out / "SOURCE.json", json.dumps({"skills_repo": "open201miles/skills", "commit": commit,
                                           "skills": origin}, indent=2) + "\n")
    if not str(entry.get("compatibility", {}).get("claude_directory", "")).startswith("not submitted"):
        check_directory_types(out)


# What the Claude directory accepts from organizations that are not Verified (refusal of 07.11.2026):
# Markdown, text, JSON, YAML and these images; LICENSE as license text; nothing that starts with #!.
DIRECTORY_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg"}
IMAGE_NAME = re.compile(r"\.(png|jpe?g|gif|webp|ico|svg)\b|\bbanner\.\*", re.I)


TEXT_SUFFIXES = {".md", ".txt", ".json", ".yaml", ".yml"}
FETCH_AND_RUN = re.compile(r"\b(curl|wget|iwr|irm)\b[^\n]{0,80}\|\s*(ba|z)?(sh|iex)\b", re.I)


def check_directory_types(out: Path) -> None:
    """Fail the build when a plugin meant for the Claude directory contains a file the directory refuses."""
    fetching = [p.relative_to(out).as_posix() for p in sorted(out.rglob("*"))
                if p.suffix.lower() in TEXT_SUFFIXES and FETCH_AND_RUN.search(p.read_text(encoding="utf-8"))]
    if fetching:  # finding RUNTIME_FETCH_EXEC of 24.12.2026, it also matches texts that warn against such a command
        raise SystemExit(f"{out.name}: names a download-and-run command in {', '.join(fetching)}. Reword it in "
                         "catalog.json (skill 'replace') or exclude the file.")
    images = [p for p in out.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES]
    named = [p.relative_to(out).as_posix() for p in sorted(out.rglob("*.md"))
             if IMAGE_NAME.search(p.read_text(encoding="utf-8"))]
    if images and named:  # refusal of 06.12.2026: the icon counts as an unchecked image once a text names an image file
        raise SystemExit(f"{out.name}: has an image and names image files in {', '.join(named)}. Reword the "
                         "text in catalog.json (skill 'replace') or leave the icon out.")
    bad = [p.relative_to(out).as_posix() for p in sorted(out.rglob("*")) if p.is_file()
           and ((p.suffix.lower() not in DIRECTORY_SUFFIXES and p.name != "LICENSE")
                or p.read_bytes()[:2] == b"#!")]
    if bad:
        raise SystemExit(f"{out.name}: files the Claude directory refuses: {', '.join(bad)}. Exclude them in "
                         "catalog.json (skill 'exclude') or mark the plugin 'not submitted'.")


def build_mcp_plugin(entry: dict) -> None:
    """MCP plugin: server started from its pinned upstream source; skills/commands authored in authored/<name>/."""
    out = ROOT / "plugins" / entry["name"]
    if out.exists():
        shutil.rmtree(out)
    authored = ROOT / "authored" / entry["name"]
    if authored.exists():
        shutil.copytree(authored, out)
    manifest = {"name": entry["name"], "description": entry["description"], "version": entry["version"],
                "author": {"name": "open201miles"}, "license": "MIT", "homepage": entry["homepage"],
                "repository": entry["homepage"], "keywords": entry["keywords"], "userConfig": entry["userConfig"]}
    write(out / ".claude-plugin" / "plugin.json", json.dumps(manifest, indent=2) + "\n")
    write(out / ".mcp.json", json.dumps({"mcpServers": entry["mcpServers"]}, indent=2) + "\n")
    write(out / "README.md", f"""# {entry['name']}

{entry['description']}

{entry['readme']}

## Install

```
/plugin marketplace add open201miles/201miles-plugins
/plugin install {entry['name']}@ellmos
```

## Data flow

{entry['data_flow']}

{compat_section(entry)}
## License

MIT (plugin files). The server is [{entry['homepage'].split('github.com/')[-1]}]({entry['homepage']}), MIT.
""")
    shutil.copy2(ROOT / "LICENSE", out / "LICENSE")
    write(out / "SOURCE.json", json.dumps({"server": entry["mcpServers"], "authored": f"authored/{entry['name']}"},
                                          indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    default = os.environ.get("SKILLS_REPO") or str(ROOT.parent / "skills")
    parser.add_argument("--skills-repo", default=default)
    args = parser.parse_args()
    skills_repo = Path(args.skills_repo).resolve()
    commit = subprocess.run(["git", "-C", str(skills_repo), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    catalog = json.loads((ROOT / "catalog.json").read_text(encoding="utf-8"))
    plugins = []
    for entry in catalog["plugins"]:
        if entry["kind"] == "skills":
            build_skill_plugin(entry, skills_repo, commit)
            source = f"./plugins/{entry['name']}"
        elif entry["kind"] == "mcp":
            build_mcp_plugin(entry)
            source = f"./plugins/{entry['name']}"
        else:
            source = entry["source"]
        plugins.append({"name": entry["name"], "source": source, "description": entry["description"]})
    market = dict(catalog["marketplace"])
    market["plugins"] = plugins
    write(ROOT / ".claude-plugin" / "marketplace.json", json.dumps(market, indent=2) + "\n")
    print(f"built {len(plugins)} plugin entries from skills commit {commit}")


if __name__ == "__main__":
    main()
