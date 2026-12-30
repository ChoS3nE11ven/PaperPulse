# Dependencies and attribution

PaperPulse uses the [Paperfind retrieval library](https://github.com/liuyq123/paperfind/tree/360286722902c31e4fd417a82a1d28258157c1f2) through its Python interfaces. The optional worker injects a local embeddings implementation in its own process. The Paperfind source distribution is a separate dependency under [Apache-2.0](https://github.com/liuyq123/paperfind/blob/360286722902c31e4fd417a82a1d28258157c1f2/LICENSE).

Optional model files come from [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41), licensed under Apache-2.0. The downloader verifies both files. No weights are distributed with this project.

The optional feed uses the [arXiv API](https://info.arxiv.org/help/api/tou.html). Respect the terms and rights associated with each work. All included paper examples are fictional. This project is independent of Zotero, arXiv, Paperfind and OpenAI.

PaperPulse code is distributed under the [Apache License 2.0](LICENSE). The optional Codex CLI and Ollama server are installed separately by the user. No credentials, hosted service access, external binaries, third-party model weights or paper PDFs are provided. Service terms and model licenses apply separately. Recheck licenses and notices before redistributing any dependency.
