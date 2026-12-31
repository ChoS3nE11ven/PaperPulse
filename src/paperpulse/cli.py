"""PaperPulse | Local shortlists, optional model review and self-delivery."""
import urllib.error
import argparse, os, sys, sqlite3, subprocess, http.client
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from xml.etree.ElementTree import ParseError
from . import arxiv, pipeline, review, zotero, setup, schedule, daily, delivery
from .support import ensure, read, save, validate

SAMPLE = Path(__file__).with_name("samples")


def demo(out, model=None, language="zh"):
    config = validate(read(SAMPLE / "config.json"))
    docs = read(SAMPLE / "papers.json")
    library = read(SAMPLE / "library.json")
    batch = pipeline.prepare(
        config, library["groups"], library["records"], docs, date(2099, 1, 15), model=model
    )
    batch["synthetic"] = True
    batch["language"] = language
    selection = read(SAMPLE / ("selection-en.json" if language == "en" else "selection.json"))
    count = pipeline.publish_local(batch, selection, out, demo=True)
    save(out / "batch.json", batch)
    print(f"{count} synthetic picks. Open {out/'digest.html'}")


def prepare(args):
    config = validate(read(args.config))
    day = args.day or datetime.now(timezone.utc).date()
    ensure(not args.out.exists(), "Choose a new run directory")
    library = args.zotero.expanduser().resolve(strict=True)
    ensure(library not in args.out.resolve().parents, "Keep output outside the library")
    groups, records = zotero.read_library(library, config)
    history = read(args.history) if args.history else {}
    if args.feed:
        docs = read(args.feed)
    else:
        docs = arxiv.fetch(
            config["categories"], day - timedelta(days=config.get("days", 5) - 1), day
        )
    batch = pipeline.prepare(config, groups, records, docs, day, history, args.model)
    args.out.mkdir(parents=True, mode=0o700, exist_ok=False)
    save(args.out / "batch.json", batch)
    print(f"{len(batch['hits'])} candidates. Review {args.out/'batch.json'}")


def parser():
    app = argparse.ArgumentParser(prog="paperpulse", description=__doc__)
    app.add_argument(
        "--home", default=Path.home() / ".paperpulse", type=Path, help="Private profile directory"
    )
    commands = app.add_subparsers(dest="cmd", required=True)
    init = commands.add_parser("init", help="Set up a private profile")
    init.add_argument("--defaults", action="store_true", help="Skip questions and use flags")
    init.add_argument("--preset", choices=["default", "robotics"], default="default")
    init.add_argument("--reviewer", choices=setup.PROVIDERS, default="rules")
    init.add_argument("--language", choices=["en", "zh"], default="en")
    init.add_argument("--topics", default="")
    init.add_argument("--model", default="", help="Model name, optional for Codex")
    init.add_argument("--limit", type=int, default=20)
    init.add_argument("--zotero", default="")
    init.add_argument("--semantic", type=Path)
    prefs = commands.add_parser(
        "prefs", help="Change reviewer, custom topics, categories, language or optional library"
    )
    prefs.add_argument("--reviewer", choices=setup.PROVIDERS)
    prefs.add_argument("--language", choices=["en", "zh"])
    prefs.add_argument("--model")
    prefs.add_argument("--topics", help="Replace custom terms, comma separated")
    prefs.add_argument("--categories")
    prefs.add_argument("--limit", type=int)
    prefs.add_argument(
        "--zotero", help="Map library collections interactively. Empty string detaches."
    )
    prefs.add_argument("--semantic", type=Path)
    commands.add_parser("doctor", help="Validate locally, without network access")
    run = commands.add_parser("run", help="Fetch arXiv and preview using your configured reviewer")
    run.add_argument("--feed", type=Path, help="Use a test feed. Selected model still runs.")
    commands.add_parser("mail", help="Configure a self-address locally. No login or send.")
    commit = commands.add_parser("daily", help="Run once and commit history. Mail requires --send.")
    commit.add_argument("--send", action="store_true")
    commit.add_argument("--at", help=argparse.SUPPRESS)
    commit.add_argument("--start", type=date.fromisoformat, help=argparse.SUPPRESS)
    job = commands.add_parser("schedule", help="Export an inactive macOS LaunchAgent")
    job.add_argument("--at", default="14:00")
    job.add_argument("--send", action="store_true")
    resolve = commands.add_parser("resolve", help="Record verified status of an uncertain delivery")
    resolve.add_argument("status", choices=("sent", "unsent"))
    demo_cmd = commands.add_parser("demo", help="Run a synthetic offline example")
    demo_cmd.add_argument("--out", type=Path, default=Path("runs/demo"))
    demo_cmd.add_argument("--language", choices=["en", "zh"], default="zh")
    demo_cmd.add_argument("--model", type=Path, help="Exercise the optional Paperfind worker")
    prep = commands.add_parser(
        "prepare", help="Read a Zotero snapshot and prepare a local shortlist"
    )
    for name in ("config", "zotero", "out"):
        prep.add_argument("--" + name, type=Path, required=True)
    prep.add_argument("--history", type=Path)
    prep.add_argument("--day", type=date.fromisoformat, help="Last UTC submission day (inclusive)")
    source = prep.add_mutually_exclusive_group(required=True)
    source.add_argument("--feed", type=Path, help="Use local JSON instead of contacting arXiv")
    source.add_argument("--fetch", action="store_true", help="Fetch public arXiv metadata")
    backend = prep.add_mutually_exclusive_group(required=True)
    backend.add_argument(
        "--model", type=Path, help="Directory containing MiniLM ONNX and tokenizer"
    )
    backend.add_argument(
        "--topics-only", action="store_true", help="Use topic rules without embeddings"
    )
    for cmd in ("score", "render", "record"):
        sub = commands.add_parser(cmd)
        sub.add_argument("batch", type=Path)
        if cmd == "score":
            sub.add_argument("ratings", type=Path)
        else:
            sub.add_argument("selection", type=Path)
            sub.add_argument("--out" if cmd == "render" else "--history", type=Path, required=True)
    return app


def main():
    args = parser().parse_args()
    previous = os.umask(0o077)
    try:
        if args.cmd == "init":
            setup.configure(args)
        elif args.cmd == "prefs":
            setup.prefs(args)
        elif args.cmd == "doctor":
            setup.doctor(args.home)
        elif args.cmd == "run":
            daily.preview(args.home, args.feed)
        elif args.cmd == "daily":
            ensure(bool(args.at) == bool(args.start), "Provide at and start together")
            daily.daily(
                args.home, args.send, schedule.clock(args.at) if args.at else None, args.start
            )
        elif args.cmd == "mail":
            base, s = setup.load(args.home)
            s["mailbox"] = delivery.address(input("Your own Gmail address (no password): ").strip())
            save(base / "settings.json", s)
            print("Address saved. No mail sent.")
        elif args.cmd == "schedule":
            schedule.export(args.home, args.at, args.send)
        elif args.cmd == "resolve":
            daily.reconcile(args.home, args.status)
        elif args.cmd == "demo":
            demo(args.out, args.model, args.language)
        elif args.cmd == "prepare":
            prepare(args)
        elif args.cmd == "score":
            for row in review.evaluate(read(args.batch), read(args.ratings)):
                print(row["id"], row["score"])
        elif args.cmd == "render":
            n = pipeline.publish_local(read(args.batch), read(args.selection), args.out)
            print(
                f"{n} picks. Local output in {args.out}"
                if n
                else "No selection. No digest generated."
            )
        elif args.cmd == "record":
            pipeline.record(read(args.batch), read(args.selection), args.history)
            print("Acknowledged locally")
        return 0
    except (
        EOFError,
        http.client.HTTPException,
        AttributeError,
        OverflowError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        sqlite3.Error,
        ParseError,
        subprocess.TimeoutExpired,
    ) as exc:
        detail = (
            str(exc)
            if type(exc) in (RuntimeError, ValueError)
            else type(exc).__name__ + " (check configuration, permissions and connectivity)"
        )
        if isinstance(exc, urllib.error.HTTPError):
            detail = f"HTTP {exc.code} from the public feed. Try again later. For an offline example use demo."
        elif isinstance(exc, urllib.error.URLError):
            detail = "Could not reach arXiv. Check the network and try again, or use demo offline."
        print("PaperPulse:", detail, file=sys.stderr)
        return 1
    finally:
        os.umask(previous)
