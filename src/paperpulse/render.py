"""Local-only multipart email generator. No mailbox access and no transport."""
from pathlib import Path
from datetime import date
from email.message import EmailMessage
from email.policy import SMTP
from email.parser import BytesParser
import html, re
from . import bylines
from .support import ensure, ID, save

MAX_PAPERS = 3


def esc(x):
    return html.escape(str(x), quote=True)


def rich(x):
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(x))


def table(contents, style="", cl=""):
    return f'<table role="presentation" width="100%" border="0" cellpadding="0" cellspacing="0" class="{cl}" style="width:100%;table-layout:fixed;border-spacing:0;{style}"><tr>{contents}</tr></table>'


def generate(selection, ranking, edition, out, demo=False):
    out = Path(out)
    items = selection["papers"]
    ensure(
        0 < len(items) <= MAX_PAPERS and len(set(p["id"] for p in items)) == len(items),
        "Digest validation failed",
    )
    index = {x["url"].split("/")[-1]: x for x in ranking}
    dt = date.fromisoformat(edition["date"]).strftime("%B %d, %Y")
    zh = edition.get("language", "zh") == "zh"
    guide = "今日导读" if zh else "Today’s shortlist"
    tip = "阅读提示" if zh else "Reading tip"
    lang = "zh-CN" if zh else "en"
    lead = selection["lead"]
    n = [
        (edition["scanned"], "eligible papers"),
        (len(ranking), "shortlisted"),
        (len(items), "selected"),
    ]
    stat = "  ·  ".join(f"{k} {v}" for k, v in n)
    face = "-apple-system,BlinkMacSystemFont,'Helvetica Neue','PingFang SC','Microsoft YaHei',Arial,sans-serif"
    plain = ["📬 Daily Research Digest", dt, stat, "", lead, ""]
    css = """body{margin:0;padding:0;-webkit-text-size-adjust:100%}p,h1,h2{margin:0}
    a{text-decoration:none}table{border-collapse:separate}td{word-break:normal;overflow-wrap:anywhere}
    @media only screen and (max-width:540px){
    .pad{padding-left:19px!important;padding-right:19px!important}.outer{padding:0!important}
    .mast{border-radius:0!important}.title{font-size:24px!important;letter-spacing:-.25px!important}
    .meta{font-size:12px!important}.desc{font-size:16px!important}.topic{font-size:22px!important}
    .tag{font-size:11px!important;padding:2px 8px!important}.story{padding-top:23px!important;padding-bottom:24px!important}}
    @media(prefers-color-scheme:dark){
    .page{background-color:#111419!important}.paper{background-color:#1c2028!important}
    .story,.bottom{border-color:#383e4a!important}.mast{background-color:#172740!important}
    .heading{color:#f2f5fc!important}.body{color:#d3dae6!important}.dim{color:#b0bace!important}
    .guide{background-color:#242e39!important;color:#d4dfef!important}
    .link{color:#94c4ff!important}.mint{color:#87e0cc!important}.tag1{background-color:#203e3b!important;color:#99e3d1!important}
    .tag2{background-color:#303653!important;color:#becbff!important}.pdf{border-color:#526783!important;color:#bfdaff!important}
    }"""
    head = f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">
    <title>Daily Research Digest · {dt}</title><style>{css}</style></head>
    <body class="page" style="margin:0;background-color:#eef1f5;font-family:{face}">
    <div style="display:none;max-height:0;max-width:0;overflow:hidden;opacity:0;mso-hide:all">{esc(lead)}</div>"""
    stats = " &nbsp;·&nbsp; ".join(f'<b style="color:#fff">{k}</b> {v}' for k, v in n)
    mast = table(
        f"""<td class="pad" style="padding:27px 34px 25px;font-family:{face}">
    <p style="font-size:12px;line-height:18px;letter-spacing:1.5px;color:#8ae3cd;font-weight:600">{dt.upper()}</p>
    <h1 class="title" style="margin:9px 0 10px;color:#ffffff;line-height:1.22;font-size:32px;letter-spacing:-.45px;font-weight:700">📬 Daily Research Digest</h1>
    <p class="meta" style="font-size:14px;line-height:21px;color:#c4d3e9">{stats}</p></td>""",
        "background-color:#152742;border-radius:16px 16px 0 0;border-top:4px solid #57c9af;",
        "mast",
    )
    intro = table(
        f"""<td class="pad guide" style="font-family:{face};background-color:#e5f4f0;padding:18px 34px;font-size:15px;line-height:1.75;color:#203d42">
    <b class="mint" style="color:#126454">{guide}</b>&nbsp; {esc(lead)}</td>"""
    )
    articles = []
    for i, x in enumerate(items, 1):
        aid = x["id"]
        ensure(ID.fullmatch(aid), "Digest validation failed")
        entry = index[aid]
        a = "https://arxiv.org/abs/" + aid
        ensure(entry["url"] == a, "Digest validation failed")
        pdf = "https://arxiv.org/pdf/" + aid
        short, sep, long = entry["title"].partition(": ")
        if not sep:
            short, long = entry["title"], ""
        tags, question, claim, note = (
            x["tags"],
            x["headline"].rstrip("？?") + ("？" if zh else "?"),
            x["finding"],
            x["why"],
        )
        icon = "⭐ " if i == 1 else ""
        label = f"{icon}{i:02}. {short}"
        references = ["演示数据，无论文链接" if zh else "Fictional example, no links"] if demo else [a, pdf]
        credits = bylines.lines(edition.get("bylines", {}).get(aid), zh)
        details = [role + "  " + value for role, value in credits]
        block = "".join(
            f'<p class="dim" style="color:#54667b;font-size:14px;line-height:1.6;margin:2px 0;overflow-wrap:anywhere">'
            f'<b class="mint" style="color:#16695e">{role}</b>&nbsp; {esc(value)}</p>'
            for role, value in credits
        )
        credits_html = f'<div style="margin:0 0 12px">{block}</div>' if block else ""
        plain.extend(
            [
                label,
                long,
                *details,
                "   ".join("〔" + t + "〕" for t in tags),
                "",
                question,
                claim.replace("**", ""),
                "",
                "💡 " + tip + "  " + note,
                "",
                *references,
                "",
                "─" * 24,
                "",
            ]
        )
        pills = ""
        for j, t in enumerate(tags[:2]):
            bg, fg = ("#daf3ec", "#126957") if not j else ("#ebedfc", "#444f99")
            pills += f'<span class="tag tag{j+1}" style="display:inline-block;white-space:nowrap;padding:3px 10px;margin:0 6px 5px 0;border-radius:6px;color:{fg};background-color:{bg};font-size:12px;font-weight:600;line-height:18px">{esc(t)}</span>'
        links = (
            f"<small>PaperPulse · {'虚构示例' if zh else 'Fictional example'}</small>"
            if demo
            else f"""<a href="{a}" style="display:inline-block;background-color:#244b8d;color:#ffffff;font-weight:600;font-size:14px;text-decoration:none;border-radius:8px;padding:0 18px;line-height:40px">arXiv ↗</a>&nbsp;&nbsp;<a href="{pdf}" class="pdf" style="display:inline-block;border:1px solid #c7d3e6;border-radius:8px;color:#244b8d;line-height:38px;font-weight:600;font-size:14px;padding:0 16px;text-decoration:none">PDF ↗</a>"""
        )
        articles.append(
            table(
                f"""<td class="pad story" style="font-family:{face};padding:29px 34px;border-bottom:1px solid #dfe5ec">
        <h2 class="topic heading" style="font-size:25px;line-height:1.26;letter-spacing:-.25px;color:#142845;font-weight:700">{esc(label)}</h2>
        <p class="desc heading" style="color:#243958;margin:6px 0 12px;font-size:17px;line-height:1.4;font-weight:600">{esc(long)}</p>
        {credits_html}<div style="line-height:1">{pills}</div>
        <p class="heading" style="color:#172d45;font-size:16px;line-height:1.6;font-weight:650;margin:13px 0 5px">{esc(question)}</p>
        <p class="body" style="font-size:15px;line-height:1.8;color:#34435a">{rich(claim)}</p>
        <div class="guide" style="background-color:#f3f6f9;border-left:3px solid #63baaa;padding:10px 14px;margin:15px 0 18px;font-size:14px;line-height:1.75;color:#384960"><b class="mint" style="color:#17665b">{tip}</b>&nbsp; {esc(note)}</div>
        {links}
        </td>""",
                "background-color:#fff;",
                "paper",
            )
        )
    footer = "论文、署名与评分均为虚构，仅演示排版。" if demo else "根据 arXiv 公开摘要整理。实验数据由作者报告，未独立复现。"
    if not zh and demo:
        footer = "Fictional papers, credits and scores for demonstration only."
    if not zh and not demo:
        footer = "Based on public arXiv abstracts. Reported results have not been independently verified."
    if edition.get("announcements"):
        footer += (
            " 数据来自 arXiv 最新一期公告，未覆盖完整检索窗口。"
            if zh
            else " Latest arXiv announcements only. Coverage of the search window is partial."
        )
    bottom = table(
        f'<td class="pad dim" style="font-family:{face};padding:20px 34px 26px;color:#627086;font-size:12px;line-height:1.8">{footer}<br>PaperPulse &nbsp;·&nbsp; {dt}</td>',
        "background-color:#fff;border-radius:0 0 16px 16px;",
        "paper",
    )
    content = mast + intro + "".join(articles) + bottom
    body = (
        head
        + table(
            f'<td class="outer" align="center" style="padding:24px 12px"><div style="max-width:666px;text-align:left;margin:0 auto">{content}</div></td>'
        )
        + "</body></html>"
    )
    txt = "\n".join(plain + [footer])
    message = EmailMessage(policy=SMTP)
    message["Subject"] = (
        "📬 Daily Research Digest · "
        + dt
        + " · "
        + str(len(items))
        + (" 篇精选" if zh else " selected")
    )
    message.set_content(txt)
    message.add_alternative(body, subtype="html", cte="quoted-printable")
    data = message.as_bytes()
    check = BytesParser(policy=SMTP).parsebytes(data)
    ensure(
        check.get_body(("html",)).get_content().strip().replace("\r\n", "\n") == body.strip(),
        "Digest validation failed",
    )
    ensure(
        not re.search(r"\bsrc\s*=|url\s*\(|@import|<script|<img|<form|<iframe", body, re.I),
        "Digest validation failed",
    )
    ensure(
        len(re.findall('href="https://arxiv.org/', body)) == (0 if demo else 2 * len(items)),
        "Digest validation failed",
    )
    ensure(not any(check.get(x) for x in ("From", "To", "Bcc", "Cc")), "Digest validation failed")
    ensure(len(body.encode()) < 94000, "Digest validation failed")
    for name, blob in [
        ("digest.html", body.encode()),
        ("digest.eml", data),
        ("digest.txt", txt.encode()),
    ]:
        save(out / name, blob)
    print("Validated multipart message without remote assets,", len(body.encode()), "HTML bytes.")
