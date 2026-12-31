# Data boundaries · 隐私边界

| Activity | Data and destination |
| --- | --- |
| Offline demo | Fictional files in the source tree. No account, network or profile. |
| Setup and preferences | Local settings, topic mappings, optional mailbox and library path in a private profile. |
| Zotero | Temporary copies of the database and WAL may contain the entire library. Queries exclude notes, annotations and attachments. The copy is cleaned on normal exit. |
| Public feed | arXiv categories and pagination, including the official Atom feed if the API is busy. No library fields in requests. |
| Selected papers | Live macOS runs can request up to three public PDFs from arXiv by ID. This reveals the selected IDs to arXiv. PaperPulse reads page one locally with PDFKit and deletes temporary files on normal exit. Public bylines can remain in the local batch and digest. |
| Optional semantic worker | Local model files and temporary search index. Installing extras contacts package and model hosts. |
| Codex or Ollama | Candidate IDs, titles up to 350 characters, abstracts up to 3,000 characters each, order, scalar interest priorities and topic match flags. Input can reveal interests. Local feeds are also forwarded when a model is selected. |
| Self-delivery | Only with explicit send. Gmail receives the digest, mailbox and normal transport metadata. The model never chooses the transport or recipient. |

Model review uses an allowlisted projection. No private library titles, raw collections, notes, account secrets or mailbox fields are appended to the prompt. Public abstracts themselves can contain personal data. Codex uses the user's separate CLI sign-in. Its invocation requests a temporary working directory, read-only execution, no approval prompts, no session rollout and disabled tools through CLI flags. It skips user configuration and never modifies it. It passes a limited environment including home paths needed for sign-in. This is not a complete operating system sandbox. Check the CLI version, policies, account usage and provider retention before opting in. Ollama is contacted on the loopback address. Verify its configuration and use local weights. A model's review can still be wrong.

The default profile is private to the current operating-system account. Issue folders contain candidates, ratings and possibly history. Log files can reveal paths. Keep these files outside public folders, review storage periodically and remove obsolete runs privately. LaunchAgent configuration also contains local paths. A pending delivery file protects against accidental duplicates. Resolve it before clearing state.

## Sharing a release

Use a clean source-only directory. Run `python3 -B scripts/check_release.py`. For a deterministic, allowlisted archive use `python3 -B scripts/check_release.py --zip ../PaperPulse.zip`. This refuses unexpected files, symbolic links, obvious secrets and local identifiers. Pattern checks cannot catch every disclosure. Review files, metadata, commit author address and any Git history manually. Never share a parent directory, settings, prompts containing live data, real email, database, attachments, cache, output logs, virtual environment, job files or account credentials.

## 中文摘要

配置、邮箱、运行记录和候选论文保存在用户私有目录。Zotero 只读临时快照，复制时可能包含整库数据。不要在共享电脑或公开同步目录运行。模型只接收候选编号、标题、摘要节选、排序、方向分值和是否命中主题。即使没有原始分类名，这些数据也可能透露研究兴趣。使用本地输入文件时，开启模型仍会提交该文件中的候选。Codex 使用本人 CLI 登录和额度，临时会话不能保证服务端零留存。Gmail 投递独立授权。打包前仍需人工复核。

## Author and affiliation lookup

After selection, live `run` and `daily` can supplement public Atom metadata. Each download has a 20-second transfer timeout and requests a 40 MiB file limit. A failed lookup falls back to feed data. No PDF text or dedicated byline fields are appended to model prompts. The offline demo, local `--feed` and manual rendering do not download PDFs.

The parser checks name matches and explicit notes on the first page. Multi-column layouts, images, abbreviated names and missing footnotes can hide credits. Check the paper itself before citing an affiliation or role.
