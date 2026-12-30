"""Generate a launchd job. Never install or load jobs from Python."""
import os, plistlib, re, sys
from datetime import date
from pathlib import Path
from . import delivery, reviewer, setup
from .support import ensure, save

LABEL = "org.paperpulse.local.daily"


def clock(value):
    ensure(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value), "Use local HH:MM")
    return value


def export(folder, at, send):
    base, s = setup.load(folder)
    hour, minute = map(int, clock(at).split(":"))
    if send:
        delivery.address(s["mailbox"])
    env = {"PATH": os.defpath}
    if s["reviewer"] == "codex":
        binary = Path(reviewer.executable())
        env["PATH"] = os.pathsep.join(
            dict.fromkeys([str(binary.parent), "/opt/homebrew/bin", "/usr/local/bin", os.defpath])
        )
        if os.getenv("CODEX_HOME"):
            env["CODEX_HOME"] = str(Path(os.environ["CODEX_HOME"]).expanduser().resolve())
    command = [
        sys.executable,
        "-B",
        str(Path(sys.argv[0]).absolute()),
        "--home",
        str(base),
        "daily",
        "--at",
        at,
        "--start",
        str(date.today()),
    ]
    if send:
        command.append("--send")
    job = dict(
        Label=LABEL,
        ProgramArguments=command,
        EnvironmentVariables=env,
        WorkingDirectory=str(base),
        RunAtLoad=True,
        ProcessType="Background",
        Nice=10,
        StartCalendarInterval={"Hour": hour, "Minute": minute},
        StartInterval=1800,
        StandardOutPath=str(base / "daily.log"),
        StandardErrorPath=str(base / "error.log"),
    )
    file = base / (LABEL + ".plist")
    save(file, plistlib.dumps(job))
    print(f"Generated {file}. No task installed. See docs/automation.md.")
