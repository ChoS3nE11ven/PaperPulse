# PaperPulse v0.4.0

A local arXiv digest for macOS. Start with keywords, add Zotero if you want dynamic interests, then choose rules, a signed-in Codex CLI or a local Ollama server.

## First run

Download and unzip the source. In its root, use Python 3.9 or newer.

```sh
python3 paperpulse.py demo --language en --out runs/example-en
python3 paperpulse.py demo --language zh --out runs/example-zh
```

For a live preview with the robotics template, use a new profile.

```sh
python3 paperpulse.py init --defaults --preset robotics
python3 paperpulse.py run
```

Open the HTML path printed by the program. These commands do not send email or create tasks. For Codex sign-in, optional semantic retrieval and privacy details, see the [README](README.md).

## New in v0.4.0

- Read author and affiliation lines in the HTML digest, plain text and email. Long lists keep the leading and final authors along with identified joint first and corresponding authors. Group credits can appear on their own.
- Live macOS runs use arXiv metadata and can retrieve the selected PDFs for local first-page checks. Unusual layouts may yield incomplete credits. No additional model call or installation is required.
- Reproduce both README screenshots offline with the English and Chinese demos. Run each in a separate output directory.

## Previous updates

- Expanded the robotics template to include robot agents, generalist policies, recovery and tactile feedback.
- When the main arXiv API returns 429 or 503, run and daily use the latest new and cross-listed Atom announcements. The digest flags reduced coverage. If no current announcements are available the run stops without advancing history.
- Added an offline tour, a rendered example and tests for feed handling. Updated the digest count to reflect papers remaining after exclusions.

## Limits and upgrade notes

The template applies to newly initialized profiles. Existing settings are preserved. Compare your profile with the [robotics template](src/paperpulse/presets/robotics.json) before deliberately changing custom mappings. A five-day search can be incomplete during API throttling. Ranking is heuristic and model claims require checking. No live email service, credentials, models, research library or active jobs are bundled. Optional integrations require your own accounts and testing. macOS is the primary target. Windows daily locking and scheduling are unsupported.
