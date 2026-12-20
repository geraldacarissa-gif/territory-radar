#!/usr/bin/env python3
"""Email connector: turn your sent and received sales emails into interaction-log rows.

Works with any mailbox that offers IMAP: Gmail (with an app password), Outlook.com,
iCloud, Fastmail. Microsoft 365 work mailboxes usually block IMAP passwords; use the
Claude or Codex Gmail / Outlook connector there instead (skills/09-log-interactions.md).

What it stores: date, account, role, channel=email, outcome, ref (a hash of the
message id so re-runs don't double count). What it never stores: subject lines,
message bodies, email addresses. Bodies are read in memory only to classify the
outcome, then discarded. Output goes to private/interactions.csv, which is git-ignored.

Matching: an email counts when the other party's domain matches a company's `website`
in territory/*.csv, or an address listed in private/contacts.csv
(columns: email, account, role) which also tells it the stakeholder's role.

Usage:
  export EMAIL_USER=you@gmail.com EMAIL_APP_PASSWORD=xxxx   # never commit these
  python engine/connectors/email_imap.py --days 14 --dry-run   # show what it would log
  python engine/connectors/email_imap.py --days 14             # append to private/interactions.csv
  python engine/radar.py                                       # re-score with the new rows
"""
import argparse, csv, email, hashlib, imaplib, os, re, sys
from datetime import date, datetime, timedelta
from email.header import decode_header, make_header
from email.utils import getaddresses, parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))
import learning  # noqa: E402

SENT_FOLDERS = ['"[Gmail]/Sent Mail"', '"Sent Items"', '"Sent"', '"Sent Messages"']

# Ordered: the first rule that matches wins. Phrases are lower-case.
RULES = [
    ("do_not_contact", ["unsubscribe me", "remove me from", "stop emailing", "do not contact", "please don't contact"]),
    ("not_now", ["not right now", "not the right time", "next quarter", "next year", "circle back", "revisit in",
                 "reach out in", "come back to me in", "after the new financial year", "in the new year", "after we finish"]),
    ("not_interested", ["not interested", "no interest", "not a priority for us", "not a fit for us"]),
    ("objection_incumbent", ["already use", "already using", "already working with", "we have a partner", "existing vendor",
                             "we've standardised on", "we have standardized on"]),
    ("objection_budget", ["no budget", "budget is frozen", "budget freeze", "can't justify the spend", "not budgeted"]),
    ("referral", ["best person to speak to", "right person is", "looping in", "cc'ing my colleague", "copying in", "speak to my colleague"]),
    ("meeting_booked", ["invitation:", "accepted:", "see you on", "calendar invite", "booked in", "locked in for"]),
    ("positive_reply", ["happy to", "keen to", "sounds good", "interested", "let's find a time", "lets find a time",
                        "would love to", "send me some times", "send through some times", "open to a chat"]),
]
AUTO = ["out of office", "automatic reply", "auto-reply", "autoreply", "on leave until", "away from the office"]
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def classify(subject, body, headers=None):
    """Return (outcome, revisit_on) for a reply from the customer, or (None, None) to skip it."""
    headers = headers or {}
    text = f"{subject}\n{body}".lower()
    if headers.get("auto-submitted", "no").lower() != "no" or any(a in text for a in AUTO):
        return None, None
    if headers.get("content-type", "").startswith("text/calendar"):
        return "meeting_booked", None
    for outcome, phrases in RULES:
        if any(p in text for p in phrases):
            return outcome, (revisit_date(text) if outcome == "not_now" else None)
    return "neutral_reply", None


def revisit_date(text, today=None):
    """Best guess at when they asked you to come back. Defaults to 90 days."""
    today = today or date.today()
    m = re.search(r"\b(?:in|after)\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*", text)
    if m:
        mon = MONTHS[m.group(1)]
        return date(today.year + (mon <= today.month), mon, 1).isoformat()
    m = re.search(r"\bin\s+(\d{1,2}|a few|two|three|six)\s+(week|month)s?", text)
    if m:
        n = {"a few": 3, "two": 2, "three": 3, "six": 6}.get(m.group(1)) or int(m.group(1))
        return (today + timedelta(days=n * (7 if m.group(2) == "week" else 30))).isoformat()
    if "next quarter" in text:
        return (today + timedelta(days=90)).isoformat()
    if "next year" in text or "new year" in text:
        return date(today.year + 1, 2, 1).isoformat()
    return (today + timedelta(days=90)).isoformat()


def domain_map():
    """website domain → account slug, from territory CSVs and data/accounts.json."""
    import json
    accounts = json.loads((ROOT / "data" / "accounts.json").read_text())["accounts"]
    dm = {}
    for f in (ROOT / "territory").glob("*.csv"):
        if f.name.upper() == "TEMPLATE.CSV":
            continue
        with f.open(newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                site = (row.get("website") or "").strip().lower()
                site = re.sub(r"^https?://", "", site).split("/")[0].removeprefix("www.")
                name = (row.get("company") or "").strip().lower()
                hit = learning.match_account(name, accounts) if name else None
                if site and hit:
                    dm[site] = hit["slug"]
    return dm, accounts


def contacts_map():
    p = ROOT / "private" / "contacts.csv"
    if not p.exists():
        return {}
    with p.open(newline="", encoding="utf-8-sig") as fh:
        return {r["email"].strip().lower(): (r.get("account", "").strip(), r.get("role", "").strip()) for r in csv.DictReader(fh) if r.get("email")}


def match(addrs, dm, cm, accounts):
    for addr in addrs:
        addr = addr.lower()
        if addr in cm:
            acc, role = cm[addr]
            hit = learning.match_account(acc, accounts) if acc else None
            if hit:
                return hit["slug"], role
        dom = addr.split("@")[-1]
        for site, slug in dm.items():
            if dom == site or dom.endswith("." + site) or site.endswith("." + dom):
                return slug, ""
    return None, None


def text_of(msg, limit=4000):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/calendar":
                return "invitation:"
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return (part.get_payload(decode=True) or b"").decode(part.get_content_charset() or "utf-8", "replace")[:limit]
        return ""
    return (msg.get_payload(decode=True) or b"").decode(msg.get_content_charset() or "utf-8", "replace")[:limit]


def strip_quoted(body):
    """Keep only the new part of a reply, so phrases you wrote don't classify their answer."""
    out = []
    for line in body.splitlines():
        if line.startswith(">") or re.match(r"^on .+ wrote:$", line.strip().lower()) or line.strip().lower().startswith("from:"):
            break
        out.append(line)
    return "\n".join(out)


def rows_from_messages(messages, me, dm, cm, accounts):
    """messages: iterable of email.message.Message. Returns interaction-log rows (no content kept)."""
    rows = []
    for msg in messages:
        frm = [a for _, a in getaddresses(msg.get_all("from", []))]
        to = [a for _, a in getaddresses(msg.get_all("to", []) + msg.get_all("cc", []))]
        try:
            d = parsedate_to_datetime(msg["date"]).date()
        except (TypeError, ValueError):
            continue
        ref = hashlib.sha256(f"{msg.get('message-id', '')}|{msg['date']}|{frm}|{to}".encode()).hexdigest()[:16]
        outgoing = any(a.lower() == me.lower() for a in frm)
        acc, role = match(to if outgoing else frm, dm, cm, accounts)
        if not acc:
            continue
        if outgoing:
            rows.append({"date": d.isoformat(), "account": acc, "role": role, "channel": "email", "outcome": "outreach_sent",
                         "note": "imported from email", "revisit_on": "", "ref": ref})
            continue
        subject = str(make_header(decode_header(msg.get("subject", ""))))
        hdrs = {"auto-submitted": msg.get("auto-submitted", "no"), "content-type": msg.get_content_type()}
        outcome, revisit = classify(subject, strip_quoted(text_of(msg)), hdrs)
        if outcome:
            rows.append({"date": d.isoformat(), "account": acc, "role": role, "channel": "email", "outcome": outcome,
                         "note": "imported from email", "revisit_on": revisit or "", "ref": ref})
    return rows


def fetch(host, user, password, days):
    since = (date.today() - timedelta(days=days)).strftime("%d-%b-%Y")
    M = imaplib.IMAP4_SSL(host)
    M.login(user, password)
    for folder in ["INBOX"] + SENT_FOLDERS:
        if M.select(folder, readonly=True)[0] != "OK":
            continue
        _, ids = M.search(None, "SINCE", since)
        for i in ids[0].split():
            _, data = M.fetch(i, "(BODY.PEEK[])")  # PEEK: doesn't mark anything as read
            if data and isinstance(data[0], tuple):
                yield email.message_from_bytes(data[0][1])
    M.logout()


def append(rows, path):
    path = Path(path)
    path.parent.mkdir(exist_ok=True)
    seen = set()
    if path.exists():
        with path.open(newline="", encoding="utf-8-sig") as fh:
            seen = {r.get("ref") for r in csv.DictReader(fh) if r.get("ref")}
    else:
        learning.write_template(path)
    new = [r for r in rows if r["ref"] not in seen]
    with path.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=learning.FIELDS)
        w.writerows(new)
    return new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("EMAIL_IMAP_HOST", "imap.gmail.com"))
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--out", default=str(ROOT / "private" / "interactions.csv"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    user, pw = os.environ.get("EMAIL_USER"), os.environ.get("EMAIL_APP_PASSWORD")
    if not user or not pw:
        sys.exit("Set EMAIL_USER and EMAIL_APP_PASSWORD (an app password, not your normal password).")
    dm, accounts = domain_map()
    rows = rows_from_messages(fetch(a.host, user, pw, a.days), user, dm, contacts_map(), accounts)
    if a.dry_run:
        for r in rows:
            print(r["date"], r["account"], r["role"] or "-", r["outcome"], r["revisit_on"])
        print(f"{len(rows)} rows (dry run, nothing written)")
        return
    new = append(rows, a.out)
    print(f"Added {len(new)} new interactions to {a.out} ({len(rows) - len(new)} already logged).")


if __name__ == "__main__":
    main()
