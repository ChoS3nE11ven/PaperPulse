![PaperPulse — Up to three papers worth reading today](assets/banner.svg)

<p align="center">
  <img src="assets/badges.svg" width="480" alt="Version 0.4.0 · Python 3.9+ · macOS · Apache 2.0">
</p>

**Turn your Zotero reading habits into a daily arXiv shortlist.** Start with keywords, add your recent collections, and use your own Codex CLI to ask what each paper contributes and where the evidence falls short.

[Download ZIP](https://github.com/ChoS3nE11ven/PaperPulse/releases/download/v0.4.0/PaperPulse-v0.4.0.zip) · [Quick start](#quick-start) · [Review with Codex](#review-with-codex) · [简体中文](README.zh-CN.md) · [Release notes](RELEASE.md)

## A sample issue

<p align="center">
  <a href="assets/digest-en.png"><img src="assets/digest-en.png" width="490" alt="Sample digest in English. Four eligible papers, three reviewed, two picks on tactile sensing and navigation."></a>
</p>

The [English preview](examples/preview-en.html) uses fictional papers, names, institutions and scores. The first paper shows a long author list. The second credits a team.

**Who wrote it?** Each paper shows authors and affiliations when available. With eight or more authors, the digest keeps the first three, the last two and anyone explicitly identified as a joint first or corresponding author. A recognized team byline stays intact.

On macOS, live runs can fetch up to three selected PDFs from arXiv and read the first page locally. Unclear affiliations are flagged as unverified. This step uses no extra model calls. [How it handles data](docs/privacy.md).

## Why PaperPulse?

- **Follow changing interests.** Selected Zotero collections give a boost to topics you have saved papers about in the past 60 days. You can also start with topics alone.
- **Read for evidence.** Codex or Ollama reviews the idea, the supporting experiments and the limitations. The default rules mode shows excerpts from the authors’ abstracts.
- **Skip quiet days.** Model review can pick zero to three papers across any mix of topics. Empty issues produce no email.

## How it works

<p align="center">
  <a href="assets/architecture.png"><img src="assets/architecture.png" width="700" alt="PaperPulse workflow. arXiv, topics and optional Zotero feed a local filter. Rules, Codex or Ollama produce a local digest with optional self-delivery."></a>
</p>

PaperPulse checks for duplicates, topic matches and evidence in the abstract. Model reviews weigh relevance (30%), novelty (25%), research insight (20%), evidence (15%) and reproducibility (10%). If reproducibility is unknown, the other scores share its weight proportionally. [Ranking details and manual review](docs/design.md)

## Quick start

Unzip the [source package](https://github.com/ChoS3nE11ven/PaperPulse/releases/download/v0.4.0/PaperPulse-v0.4.0.zip) and open a terminal in the folder containing `paperpulse.py`. The core runs on macOS with Python 3.9 or newer and uses only the standard library.

**Try the offline demo.** This command needs no account, network access or library.

```sh
python3 paperpulse.py demo --language en
```

Open `runs/demo/digest.html`. For another run, add `--out runs/another-demo`. To explore the review options offline, open `docs/showcase.html` from the extracted folder.

**Get a live preview.** Choose your topics and arXiv categories in the wizard. You can select `codex` here if you have already signed in. Skip the Zotero prompt to start without a library.

```sh
python3 paperpulse.py init
python3 paperpulse.py run
```

Run `init` once per profile. On subsequent days, `run` fetches recent submissions and prints the preview path if any papers qualify. It leaves history unchanged and sends no mail.

## Review with Codex

Install the [Codex CLI](https://developers.openai.com/codex/cli/) and check `codex login status`. If necessary, run `codex login` and complete [sign-in](https://developers.openai.com/codex/auth/). Check that `codex exec --help` lists `--ephemeral`, `--ignore-user-config` and `--output-schema`.

**Already initialized?** Switch the reviewer and generate a preview.

```sh
python3 paperpulse.py prefs --reviewer codex
python3 paperpulse.py run
```

**Starting fresh?** You can skip the wizard and use the robotics preset.

```sh
python3 paperpulse.py init --defaults --reviewer codex --preset robotics --topics "robot learning,contact sensing"
python3 paperpulse.py run
```

Each nonempty shortlist requests one [Codex CLI review](https://developers.openai.com/codex/noninteractive/) using your account. Previews can consume quota. By default, at most 20 candidate titles, abstracts and interest signals go to the reviewer. Read the [data boundaries](docs/privacy.md) before opting in. No model runs during `demo`, `init` or `doctor`.

## Personalization

Use `python3 paperpulse.py prefs` to adjust a profile. The following examples are independent.

| Goal | Command |
| --- | --- |
| Replace extra topics and categories | `python3 paperpulse.py prefs --topics "3D perception,robot learning" --categories cs.CV,cs.RO` |
| Write in Chinese and review up to 12 candidates | `python3 paperpulse.py prefs --language zh --limit 12` |
| Map Zotero collections by name | `python3 paperpulse.py prefs --zotero ~/Zotero` |
| Disconnect Zotero and embeddings | `python3 paperpulse.py prefs --zotero ""` |
| Read excerpts without a model | `python3 paperpulse.py prefs --reviewer rules` |
| Use an installed local model | `python3 paperpulse.py prefs --reviewer ollama --model LOCAL_NAME --limit 6` |
| Check the local configuration | `python3 paperpulse.py doctor` |

For Ollama, replace `LOCAL_NAME` with an installed model that supports [structured output](https://docs.ollama.com/capabilities/structured-outputs). Start the server locally and verify the model fits your context window. An invalid review stops the run. PaperPulse never switches providers automatically.

Profiles live under `~/.paperpulse`. To isolate a second profile, place `--home PATH` before the command. The default search window covers five UTC submission days. On HTTP 429 or 503, `run` and `daily` use the latest arXiv Atom announcements and flag the narrower coverage.

### Optional semantic search

With Python 3.11 and a mapped Zotero library, run these commands in a fresh source folder. The installer downloads dependencies and checksummed MiniLM files and stops if `.venv` already exists.

```sh
sh scripts/install.sh --semantic
.venv/bin/paperpulse prefs --semantic models/minilm
.venv/bin/paperpulse doctor
.venv/bin/paperpulse run
```

Keep using `.venv/bin/paperpulse` for this profile, including when exporting a schedule. For the basic isolated CLI, use `sh scripts/install.sh` without the extra flag.

## Automation and delivery

| Command | Effect |
| --- | --- |
| `python3 paperpulse.py run` | Preview locally without marking papers as processed. |
| `python3 paperpulse.py daily` | Generate locally once per day and record processed candidates. |
| `python3 paperpulse.py schedule --at 14:00` | Export an inactive macOS schedule. No job is installed. |

Keep local output or opt into Gmail delivery to yourself. Sending requires separate credentials and an explicit `--send`. Follow the [automation and recovery guide](docs/automation.md) before enabling it.

## Privacy and license

Zotero queries run against a temporary snapshot. Keep your profile, issue folders, credentials and library outside the repository. See [privacy and release checks](docs/privacy.md).

The primary platform is macOS. `run` and `daily` require POSIX file locking. Tests simulate model calls and SMTP delivery. Run `python3 -B -m unittest discover -s tests` and `python3 -B scripts/check_release.py` from clean source. The release audit rejects caches, virtual environments and other generated files.

[Apache License 2.0](LICENSE) · [Third-party notices](THIRD_PARTY.md) · [Release notes](RELEASE.md)
