# Changelog

All notable changes to this repository will be documented in this file.

## [Unreleased]

### Changed
- `ellmos-dev-quality`, `ellmos-decision-kit` and `ellmos-mermaid-lint` are now `201miles-dev-quality` 0.4.0, `201miles-decision-kit` 0.3.0 and `201miles-mermaid-lint` 0.2.0. The `renames` map of the marketplace moves the setting of an existing installation to the new name; after `/plugin marketplace update ellmos`, install the plugin once under the new name (measured with the CLI). Apart from the wording below, the skills are unchanged. The marketplace is still called `ellmos`, because its name is part of every installed plugin ID.
- `201miles-dev-quality`: `repo-publish-check` no longer names banner files. The Claude directory refused 0.3.2, since the icon counts as an image that cannot be checked once a skill names image files. The new catalog key `replace` rewords a skill for its plugin, and `tools/build.py` stops when a plugin for the directory has an image and still names image files.
- Support and privacy links point to `open201miles.github.io`.

### Fixed
- `201miles-dev-quality` 0.4.1, `201miles-decision-kit` 0.3.1, `201miles-mermaid-lint` 0.2.1: the metadata keys of the skills start with `mile201-`. Keys that start with a digit made the Claude directory refuse the plugin ("Plugin couldn't be read completely"). The build now writes plain `key: "value"` lines and stops on such a key and on a text that names a download-and-run command.
- Claude plugin directory refusal of 2026-12-05 (commit 2662c97, `Directory policy failed`): the icon of `ellmos-decision-kit` and `ellmos-dev-quality` now lives at `.claude-plugin/icon.png` and `plugin.json` points there (`tools/build.py directory_fields()`); the old `assets/` folder in the plugin is removed by the build.
- `ellmos-dev-quality` 0.3.2: `repo-publish-check` 1.7.1 no longer generates a missing banner with an AI model (it only reports it as a finding), which the directory policy rejected as a skill that generates media.
- `ellmos-decision-kit` 0.2.1: only the icon path changes. The plugin stays pinned to skills commit `1a4e610a` (catalog key `skills_commit`), because the newer decision-draw/decision-briefing ship scripts, templates and a Tk viewer that the directory refuses.
- Banner image lines in the README files copied from skills are dropped like those in `SKILL.md` (the banner file is not part of a plugin, `../banner.png` pointed nowhere).

### Added
- Catalog key `skills_commit`: build a skill plugin from a pinned commit of the skills repo while other plugins follow the current one. `ellmos-mermaid-lint` is pinned the same way so this change does not alter its content.

### Added
- Multi-OS CI matrix workflow (`.github/workflows/ci.yml`) covering `ubuntu-latest`, `windows-latest`, and `macos-latest` across Python `3.10`–`3.13`.
- Weekly Dependabot configuration (`.github/dependabot.yml`) for `pip` and `github-actions`.
- Bilingual GitHub issue templates (`.github/ISSUE_TEMPLATE/config.yml`, `bug_report.md`, `feature_request.md`).
- Governance and LLM entrypoint files: `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CONTRIBUTING.md`, `SKILL.md`, `llms.txt`, `llm.txt`, and `README_de.md`.
- PEP 621/639 `pyproject.toml` configuration (build metadata, PyYAML dependency, Ruff lint config, and Pytest config without relative `--basetemp`).
- Automated contract and build-helper test suite in `tests/test_marketplace_contracts.py` and `tests/test_metadata.py`.

### Changed
- Hardened `.gitignore` against Python/Ruff/Pytest caches, multi-host sync conflict copies, lock files, agent state folders, and internal `*MARKETING-LOG.txt` logs, while un-ignoring tracked `plugins/ellmos-decision-kit/evals/` Markdown fixtures.
- Updated `README.md` with language switcher, status badges, LLM install/usage guidance, and links to governance docs (preserving the existing `assets/banner.svg` header and plugin tables).
