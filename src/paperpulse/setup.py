"""Private user configuration. Only init asks interactive questions."""
from pathlib import Path
import os, sys
from . import model, zotero
from .support import ensure, read, save, validate

PRESETS = Path(__file__).with_name("presets")
PROVIDERS = ("rules", "codex", "ollama")


def root(folder, create=False):
    base = Path(folder).expanduser().absolute()
    ensure(not base.is_symlink(), "Choose a private directory, not a symlink")
    base = base.resolve()
    ensure(
        not any(
            (p / "zotero.sqlite").exists() or (p / "paperpulse.py").exists()
            for p in [base, *base.parents]
        ),
        "Keep settings outside your source and library",
    )
    if create:
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
    ensure(base.is_dir(), "Run init first")
    if os.name == "posix":
        ensure(
            base.stat().st_uid == os.getuid() and not base.stat().st_mode & 0o077,
            "Use a private directory owned by you with mode 700",
        )
    return base


def check(settings, base):
    validate(settings["research"])
    ensure(
        settings["reviewer"] in PROVIDERS and settings["language"] in ("en", "zh"),
        "Invalid reviewer or language",
    )
    ensure(
        type(settings["limit"]) == int and 1 <= settings["limit"] <= 85,
        "Set limit between 1 and 85",
    )
    ensure(isinstance(settings["model"], str), "Invalid model")
    if settings["reviewer"] == "ollama":
        ensure(settings["model"], "Choose an Ollama model")
    if settings["zotero"]:
        lib = Path(settings["zotero"]).expanduser()
        ensure(lib.is_absolute() and (lib / "zotero.sqlite").is_file(), "Check Zotero data path")
        ensure(lib.resolve() not in [base, *base.parents], "Keep settings outside Zotero")
    if settings["semantic"]:
        ensure(
            settings["zotero"] and sys.version_info >= (3, 11),
            "Semantic search needs Zotero and Python 3.11",
        )
        model.verify(Path(settings["semantic"]).expanduser())
    return settings


def load(folder):
    base = root(folder)
    return base, check(read(base / "settings.json"), base)


def topics(cfg, keywords):
    for word in filter(None, (w.strip() for w in keywords.replace("，", ",").split(","))):
        if "Custom" not in cfg["areas"]:
            cfg["areas"]["Custom"] = {"base": 2, "collections": ["Custom"]}
        cfg["focus"].append(dict(name=word, terms=[word], area="Custom", bonus=3))


def prefs(args):
    base = root(args.home)
    s = read(base / "settings.json")
    if args.reviewer and args.reviewer != s["reviewer"]:
        s["reviewer"] = args.reviewer
        s["model"] = ""
    for name in ("model", "language", "limit"):
        if getattr(args, name) is not None:
            s[name] = getattr(args, name)
    if args.topics is not None:
        s["research"]["focus"] = [f for f in s["research"]["focus"] if f["area"] != "Custom"]
        topics(s["research"], args.topics)
    if args.categories:
        s["research"]["categories"] = [x.strip() for x in args.categories.split(",")]
    if args.zotero is not None:
        s["zotero"] = str(Path(args.zotero).expanduser().resolve()) if args.zotero else ""
        if s["zotero"]:
            for area, group in s["research"]["areas"].items():
                value = input(
                    f"{area} collections, separate names with | (Enter keeps defaults): "
                ).strip()
                if value:
                    group["collections"] = [x.strip() for x in value.split("|")]
            zotero.read_library(s["zotero"], s["research"])
        else:
            s["semantic"] = ""
    if args.semantic:
        s["semantic"] = str(args.semantic.expanduser().resolve())
    check(s, base)
    save(base / "settings.json", s)
    print("Preferences saved locally. No network request.")


def configure(args):
    base = root(args.home, True)
    target = base / "settings.json"
    ensure(not target.exists(), "Profile exists. Edit settings.json or choose a different --home.")

    def ask(label, default):
        return default if args.defaults else (input(f"{label} [{default}] ").strip() or default)

    preset = ask("Research template (default / robotics)", args.preset)
    ensure(preset in ("default", "robotics"), "Unknown template")
    cfg = read(PRESETS / (preset + ".json"))
    keywords = ask("Extra English topics, comma separated (optional)", args.topics)
    topics(cfg, keywords)
    cats = ask("arXiv categories", ",".join(cfg["categories"]))
    cfg["categories"] = [c.strip() for c in cats.split(",")]
    reviewer = ask(
        "Reviewer (rules / codex / ollama). Model modes share candidate abstracts", args.reviewer
    )
    name = args.model
    if reviewer == "ollama" and not name:
        name = ask("Installed local Ollama model", "")
    language = ask("Digest language (en / zh)", args.language)
    library = ask("Zotero data directory (optional, ~ allowed)", args.zotero)
    if library:
        library = str(Path(library).expanduser().resolve())
        for area, group in cfg["areas"].items():
            values = ask(
                f"Collection names for {area} separated by |", "|".join(group["collections"])
            )
            group["collections"] = [x.strip() for x in values.split("|")]
    settings = dict(
        reviewer=reviewer,
        language=language,
        model=name,
        zotero=library,
        limit=args.limit,
        semantic=str(args.semantic.expanduser().resolve()) if args.semantic else "",
        research=cfg,
        mailbox="",
    )
    check(settings, base)
    if library:
        zotero.read_library(library, cfg)
    save(target, settings)
    print(f"Saved private profile {target}\nNext: run doctor, then run. Mail is off.")


def doctor(folder):
    base, s = load(folder)
    if s["zotero"]:
        groups, records = zotero.read_library(s["zotero"], s["research"])
        print(f"Zotero snapshot OK. {len(groups)} matching collections, {len(records)} papers.")
    if s["reviewer"] == "codex":
        from .reviewer import executable

        executable()
        print("Codex executable found. Check sign-in separately with codex login status.")
    if s["reviewer"] == "ollama":
        print("Ollama must already be running locally.")
    if s["semantic"]:
        from importlib.util import find_spec

        ensure(
            all(find_spec(n) for n in ("onnxruntime", "paperfind", "tokenizers")),
            "Install semantic extras",
        )
    if s["mailbox"]:
        from .delivery import address

        address(s["mailbox"])
    print(
        f"Profile OK. Reviewer {s['reviewer']}, up to {s['limit']} candidates. Mail configured: {bool(s['mailbox'])}."
    )
    print("Offline check only. No login, inference, network, scheduler or delivery test.")
