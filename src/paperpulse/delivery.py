"""Opt-in SMTP over TLS, always from and to the same account."""
from email.parser import BytesParser
from email.policy import SMTP
from email.utils import formatdate, make_msgid
import os, re, smtplib, ssl, subprocess, sys
from .support import ensure

SERVICE = "PaperPulse SMTP"


def address(value):
    ensure(
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9_+.-]+@(?:gmail\.com|googlemail\.com)", value, re.I),
        "Configure one Gmail address with the mail command",
    )
    return value


def credential(user):
    secret = os.environ.get("PAPERPULSE_SMTP_SECRET")
    if not secret and sys.platform == "darwin":
        result = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-a", user, "-s", SERVICE, "-w"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        if not result.returncode:
            secret = result.stdout.decode().strip()
    ensure(secret, "Set PAPERPULSE_SMTP_SECRET or add a PaperPulse SMTP Keychain entry")
    return secret


def deliver(user, raw, before_send):
    user = address(user)
    msg = BytesParser(policy=SMTP).parsebytes(raw)
    allowed = {"subject", "content-type", "mime-version"}
    ensure(
        all(k.lower() in allowed for k in msg.keys())
        and len(msg.get_all("Subject", [])) == 1
        and msg.get_content_type() == "multipart/alternative",
        "Unexpected mail headers",
    )
    msg["From"] = msg["To"] = user
    msg["Message-ID"] = make_msgid(domain="paperpulse.invalid")
    msg["Date"] = formatdate(localtime=True)
    wire = msg.as_bytes()
    key = credential(user)
    try:
        client = smtplib.SMTP_SSL(
            "smtp.gmail.com", 465, timeout=45, context=ssl.create_default_context()
        )
        try:
            client.login(user, key)
            before_send()
            ensure(not client.sendmail(user, [user], wire), "Unconfirmed SMTP response")
        finally:
            client.close()
    except (smtplib.SMTPException, OSError):
        raise RuntimeError(
            "SMTP failed. Check account and pending status before retrying."
        ) from None
