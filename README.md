<p align="center">
  <img src="assets/banner.svg" alt="ellmos-plugins banner" width="100%">
</p>

# ellmos-plugins

**Language:** **English** | [Deutsch](README_de.md)

[![CI](https://github.com/open201miles/201miles-plugins/actions/workflows/ci.yml/badge.svg)](https://github.com/open201miles/201miles-plugins/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-12%20passed-brightgreen)](#how-this-repository-is-built)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Claude Code Marketplace](https://img.shields.io/badge/Claude%20Code-Marketplace-blueviolet)](#ellmos-plugins)
[![LLM Ready](https://img.shields.io/badge/LLM-SKILL.md%20%7C%20llms.txt-informational)](llms.txt)
[![Verified](https://img.shields.io/badge/Verified-2026--11--18-lightgrey)](#how-this-repository-is-built)

The **201miles** Claude Code plugin marketplace: plugins from open201miles for mixed agent teams, workflow
gates and reusable skills.

```
/plugin marketplace add open201miles/201miles-plugins
/plugin install <plugin>@ellmos
```

The marketplace itself is still called `ellmos`. `ellmos-dev-quality`, `ellmos-decision-kit` and `ellmos-mermaid-lint` are now `201miles-…`:
update the marketplace and install the plugin once under its new name.

| Plugin | What it does | Where it lives |
|---|---|---|
| `ellmos-lock-master` | File-based locks for mixed agent teams; hooks block edits and pushes a foreign lock covers | [open201miles/lock-master](https://github.com/open201miles/lock-master) |
| `workflowhooker` | Closing gate with one rework round, drift and scope warnings | [open201miles/workflowhooker](https://github.com/open201miles/workflowhooker) |
| `201miles-dev-quality` | Bug sweeps, bug-fix protocol, zipper merges, pre-publication checks, renames, dev cycle | `plugins/201miles-dev-quality` (generated) |
| `201miles-mermaid-lint` | Mermaid blocks checked with the real parser and confirmed on the GitHub page (installs npm packages, so marketplace only) | `plugins/201miles-mermaid-lint` (generated) |
| `201miles-decision-kit` | Decide, decision briefings, decision shots, dependency paths, one-piece drafts | `plugins/201miles-decision-kit` (generated) |

### Install with your LLM

Copy this prompt into Claude Code or another coding agent to add and verify the marketplace:

```text
Read https://raw.githubusercontent.com/open201miles/201miles-plugins/main/llms.txt and https://raw.githubusercontent.com/open201miles/201miles-plugins/main/SKILL.md, then guide me through adding the open201miles/201miles-plugins Claude Code marketplace and installing the plugins I need.
```

## How this repository is built

- `catalog.json` is the single source: every plugin, its description, keywords and compatibility.
- `tools/build.py` generates the skill plugins from [open201miles/skills](https://github.com/open201miles/skills)
  (English `SKILL.en.md` → `SKILL.md`, frontmatter reduced to the Agent Skills fields, banners left out) and writes
  `.claude-plugin/marketplace.json`. Plugins with their own code stay in their own repository and are only listed
  here. Do not edit `plugins/` by hand; change the skills repository or the catalog and run
  `python tools/build.py --skills-repo <path>`.
- Each generated plugin records its source commit in `SOURCE.json`.
- A plugin submitted to the Claude directory may only hold Markdown, text, JSON, YAML, images and its LICENSE
  (rule for organizations that are not Verified). `tools/build.py` stops when such a plugin contains anything else;
  a skill entry in `catalog.json` can leave folders out with `"exclude": ["scripts"]`.
- Eval suites live in `evals/<plugin>/`, not inside the plugin, because their scaffold scripts are shell files. To run
  them, copy the suite in, run, and remove the copy (`plugins/*/evals/` is ignored by git):
  `cp -r evals/201miles-dev-quality plugins/201miles-dev-quality/evals && claude plugin eval plugins/201miles-dev-quality --scaffold; rm -r plugins/201miles-dev-quality/evals`.
- Local verification: `ruff check .`, `pytest -ra -v`, and `claude plugin validate .`.

## Pin Governance (Security Plugins)

Security-critical plugins that intercept file edits and git commands (such as `ellmos-lock-master`) MUST NOT float on unpinned branches or mutable heads. In `catalog.json` and `.claude-plugin/marketplace.json`, these plugins are pinned to both an explicit tag reference and the exact commit SHA:

- **Current Pin:** `ellmos-lock-master` is pinned to `ref: "v1.11.0"` (`sha: "a01129ccd7e232df32e309b539171e0144330102"`).

### Mandatory Process for Bumping a Pin

Bumping a pin for a security plugin requires a strict 5-step gate before adoption:

1. **Verify Annotated Tag:** Inspect the upstream tag object (e.g. `git cat-file -t <tag>`). The tag must be annotated and point to the exact target commit SHA.
2. **Adversarial Probe & Live Acceptance Stage A (`--plugin-dir`):** Check out the tag in an isolated directory and validate its hooks using fresh `claude -p` runs with `--plugin-dir <checkout>` against the full adversarial test matrix (e.g. foreign lock denial on push/edit across all syntax forms, own lock allowance, worker-owner subagent ID resolution, and differential comparison against the previous version). Never execute marketplace updates during Stage A.
3. **Catalog Update & Manifest Regeneration:** Update `ref` and `sha` for the plugin in `catalog.json`, run `python tools/build.py`, and run `claude plugin validate .` to verify that the generated `.claude-plugin/marketplace.json` is valid.
4. **Pull Request & Independent Review:** Submit a pull request on `open201miles/201miles-plugins`. Review must be performed by an independent model instance or operator.
5. **Live Acceptance Stage B (Live Marketplace Path):** Only after merge and user sign-off, execute the real update path (`claude plugin marketplace update ellmos` followed by `claude plugin update ellmos-lock-master@ellmos`). Verify the runtime status and cache path in a clean session.

## Compatibility

Every plugin README carries a compatibility table (Claude Code, Claude directory, Codex, Gemini/Antigravity, Kimi,
BACH, Ocean) generated from `catalog.json`.

## Governance & Documentation

- [Contributing](CONTRIBUTING.md) · [Security Policy](SECURITY.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Changelog](CHANGELOG.md)
- LLM Entrypoints: [SKILL.md](SKILL.md) · [llms.txt](llms.txt) · [llm.txt](llm.txt)

## License

MIT — see [LICENSE](LICENSE).
