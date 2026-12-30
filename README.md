![PaperPulse banner](assets/banner.svg)

# PaperPulse

**A short research digest shaped by what you read.** Pick topics or connect selected Zotero collections. PaperPulse filters recent arXiv submissions, then turns the shortlist into up to three reading suggestions. You can review the result before enabling any delivery.

[Release notes](RELEASE.md) · [简体中文](README.zh-CN.md) · [Open the local tour](docs/showcase.html) · [Sample digest](examples/preview.html) · [Privacy](docs/privacy.md) · [Scheduling](docs/automation.md)

## Try it offline

Unzip the source, open a terminal in the folder containing `paperpulse.py` and use Python 3.9 or newer. The core has no third-party Python dependencies. No installer, account, Git repository or background service is needed.

```sh
python3 paperpulse.py demo
```

Open `runs/demo/digest.html`. This Chinese sample uses five fictional submissions and fixed scores. For another run add `--out runs/another-demo`. The tour and sample also open from disk without Python.

<details>
<summary>See the rendered sample with fictional papers</summary>

![Example digest](assets/digest.png)

</details>

## Make your first digest

```sh
python3 paperpulse.py init
python3 paperpulse.py run
```

Choose a starting template, enter English terms separated by commas, and confirm the arXiv categories. Press Enter to accept each default. Leave the Zotero path empty to start with topics alone. The wizard saves a private profile and never runs the reviewer. The second command queries arXiv and prints a local preview path when there are picks. It never sends mail or commits history.

### Start directly with Codex

Install the [Codex CLI](https://developers.openai.com/codex/cli/) separately. In your own terminal check `codex login status`. If needed, run `codex login` and finish [sign-in](https://developers.openai.com/codex/auth/) in your browser. Use a compatible CLI exposing `--ephemeral`, `--ignore-user-config` and `--output-schema` in `codex exec --help`. CLI access and usage depend on your own account. PaperPulse never asks for a token.

With a fresh profile, use these two commands **instead of** the wizard.

```sh
python3 paperpulse.py init --defaults --reviewer codex --preset robotics --topics "robot learning,contact sensing"
python3 paperpulse.py run
```

Already ran `init`? Switch with `python3 paperpulse.py prefs --reviewer codex`. Use `--language zh` for Chinese. The Codex path uses [non-interactive execution](https://developers.openai.com/codex/noninteractive/) and your existing CLI sign-in. Each nonempty review requests one model run, defaulting to 20 candidates. A preview can consume quota. No model is called by `demo`, `init` or `doctor`. Check the [data boundary](docs/privacy.md) before using model review.

| Reviewer | How it works | Setup after initialization |
| --- | --- | --- |
| Rules, default | Keep retrieval order, show author excerpts, no model scores | `prefs --reviewer rules` |
| Codex | Evaluate the shortlist and explain the strongest ideas | `prefs --reviewer codex`, optional `--model NAME` |
| Ollama | Ask an already running local server for [structured output](https://docs.ollama.com/capabilities/structured-outputs) | `prefs --reviewer ollama --model LOCAL_NAME --limit 6` |

Use an installed Ollama model that fits your context window. The client talks directly to loopback, disables redirects and never pulls models. Verify the server and its model are local. Invalid responses stop the run. No backend fallback occurs.

## Personalize without editing code

Prefix the commands below with `python3 paperpulse.py`. Use `--home PATH` **before** the command to isolate profiles. Settings, run folders, logs and history stay under `~/.paperpulse` by default. Repeating `init` cannot replace a profile.

| Goal | Command |
| --- | --- |
| Replace extra keywords and change arXiv feeds | `prefs --topics "vision language,3D perception" --categories cs.CV,cs.RO` |
| Switch the writing language and cap review size | `prefs --language zh --limit 12` |
| Connect Zotero and map collections by name | `prefs --zotero ~/Zotero` |
| Disconnect the library and embeddings | `prefs --zotero ""` |
| Check paths, selected collections and prerequisites offline | `doctor` |
| Generate an issue and advance history once per day | `daily` |
| Prepare opt-in self-delivery or scheduling | [Automation guide](docs/automation.md) |

The five-day search window uses UTC submission dates. On HTTP 429 or 503, run and daily use the latest arXiv Atom announcements and label reduced coverage. Collection weights reflect the last 60 days. Topic matches, evidence signals and duplicate removal narrow the pool. The review considers relevance, novelty, transferable insight, evidence and reproducibility. There are no topic quotas. A day with no picks produces no email. Rules mode uses retrieval signals alone. Full settings live in `settings.json` under your profile. See [ranking and manual review](docs/design.md).

## Architecture

```mermaid
flowchart LR
  A[arXiv metadata] --> C[Local filter and deduplication]
  B[Topics] --> C
  Z[Optional Zotero snapshot] --> W[60-day weights and optional MiniLM]
  W --> C
  C --> R{Reviewer}
  R -->|Codex or Ollama| V[Validate scores and picks]
  R -->|Rules| E[Extract excerpts]
  V --> H[HTML / text / EML]
  E --> H
  H --> P[Private preview]
  H -->|daily with explicit send| M[Self-only Gmail SMTP]
```

## Optional semantic search

With Python 3.11 and a mapped Zotero library, run these commands from a fresh source folder. Installation downloads dependencies and checksummed model files. It refuses an existing `.venv`. Keep the project in place after scheduling.

```sh
sh scripts/install.sh --semantic
.venv/bin/paperpulse prefs --semantic models/minilm
.venv/bin/paperpulse doctor
.venv/bin/paperpulse run
```

Keep using `.venv/bin/paperpulse` for this profile, including when exporting a schedule. For a basic isolated CLI installation use `sh scripts/install.sh` without the extra flag. The checkout launcher needs neither install step.

## Verification and limitations

Tested on macOS with synthetic data, mocked model services and simulated SMTP. POSIX locking is required for `run` and `daily`. Scheduling targets macOS. Live accounts, delivery and other platforms require separate verification. From clean source run `python3 -B -m unittest discover -s tests` and `python3 -B scripts/check_release.py`. The release audit rejects generated files, including caches and virtual environments.

[Apache License 2.0](LICENSE) covers the project code. See [third-party notices](THIRD_PARTY.md) for optional dependencies and data sources.
