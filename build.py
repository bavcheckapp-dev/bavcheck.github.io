#!/usr/bin/env python3
"""
Regenerate the BavCheck legal website from the app's Swift source of truth.

Reads:
  ios/Features/Profile/PrivacyPolicyView.swift
  ios/Features/Profile/TermsOfUseView.swift
Writes (next to this script):
  index.html, privacy.html, terms.html, 404.html

NOT generated: support.html is hand-maintained. It is still published, and index.html
links to it — that link is emitted here, so it survives regeneration. It was previously
added by editing index.html directly on GitHub, which meant the next run of this script
silently deleted it. Any future page must be linked from here, not from the built output.

Its FAQ repeats tier limits that are enforced in code, so check it against
SubscriptionService/RateLimiter whenever those change: it claimed "unlimited manual
fault-code reading" while free users have only seen the first 3 DTCs in full detail.

Run from anywhere:
  python3 build.py --app /Users/adriangratar/BavCheck

The website content is derived from the app text, so the two can never drift:
edit the Swift legal copy, rerun this script, push.
"""
import argparse, html, os, re, sys

# ---- Swift string-literal parsing -------------------------------------------

def parse_swift_string(src, i):
    """src[i] must be the opening quote. Returns (decoded_str, index_after_close)."""
    assert src[i] == '"'
    i += 1
    out = []
    while i < len(src):
        c = src[i]
        if c == '\\':
            nxt = src[i + 1]
            out.append({'n': '\n', 't': '\t', '"': '"', '\\': '\\', "'": "'", '0': '\0'}.get(nxt, nxt))
            i += 2
            continue
        if c == '"':
            return ''.join(out), i + 1
        out.append(c)
        i += 1
    raise ValueError("unterminated string literal")


def find_literal_after(src, key, start=0):
    """Find `key` (e.g. 'body:'), then parse the string literal that follows."""
    m = re.compile(re.escape(key) + r'\s*').search(src, start)
    if not m:
        return None
    i = m.end()
    while src[i] != '"':
        i += 1
    text, end = parse_swift_string(src, i)
    return text, end


def parse_sections(src):
    """Extract ordered (title, body) pairs from the `sections` array."""
    sections = []
    for m in re.finditer(r'\btitle:\s*"', src):
        title, after = parse_swift_string(src, m.end() - 1)
        body_res = find_literal_after(src, 'body:', after)
        if body_res:
            sections.append((title, body_res[0]))
    return sections


def effective_date(src):
    m = re.search(r'Effective:\s*([^"]+)"', src)
    return m.group(1).strip() if m else ""


def disclaimer_text(src):
    """The amber 'NOT PROFESSIONAL ADVICE' banner body in the Terms view."""
    for m in re.finditer(r'"', src):
        try:
            text, _ = parse_swift_string(src, m.start())
        except ValueError:
            continue
        if text.startswith("BavCheck is a decision-support tool"):
            return text
    return ""

# ---- HTML rendering ----------------------------------------------------------

def render_body(body):
    """Turn a section body into HTML: paragraphs, with '•'-prefixed runs as <ul>."""
    blocks = []
    buf_list = []

    def flush_list():
        if buf_list:
            items = "".join(f"<li>{html.escape(x)}</li>" for x in buf_list)
            blocks.append(f"<ul>{items}</ul>")
            buf_list.clear()

    for para in body.split("\n\n"):
        lines = para.split("\n")
        if all(l.strip().startswith("•") for l in lines if l.strip()):
            for l in lines:
                l = l.strip()
                if l.startswith("•"):
                    buf_list.append(l[1:].strip())
        else:
            flush_list()
            blocks.append(f"<p>{html.escape(para).replace(chr(10), '<br>')}</p>")
    flush_list()
    return "\n        ".join(blocks)


CSS = """
:root{
  --bg:#0A0A0B; --card:#141416; --line:#26262a;
  --text:#EDEDEF; --dim:#B4B4BC; --mute:#7A7A83;
  --cyan:#00AEEF; --amber:#F5A623;
}
@media (prefers-color-scheme: light){
  :root{ --bg:#F6F7F9; --card:#FFFFFF; --line:#E2E4E8;
         --text:#1A1A1E; --dim:#3C3C44; --mute:#6A6A72; }
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  line-height:1.6;-webkit-font-smoothing:antialiased}
.wrap{max-width:760px;margin:0 auto;padding:48px 22px 80px}
a{color:var(--cyan);text-decoration:none}
a:hover{text-decoration:underline}
header.site{display:flex;align-items:baseline;gap:12px;margin-bottom:8px}
header.site .name{font-size:22px;font-weight:700;letter-spacing:.5px}
header.site .tag{color:var(--mute);font-size:13px}
.badge{display:inline-flex;align-items:center;gap:8px;margin:18px 0 34px;
  padding:8px 14px;background:var(--card);border:1px solid var(--line);
  border-radius:10px;color:var(--mute);font-size:13px;
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
h1{font-size:30px;margin:.2em 0 .1em;letter-spacing:-.02em}
section{margin:30px 0}
section h2{color:var(--cyan);font-size:12px;font-weight:600;letter-spacing:1.4px;
  text-transform:uppercase;margin:0 0 10px;
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
section p{color:var(--dim);margin:0 0 12px}
section ul{color:var(--dim);margin:0 0 12px;padding-left:20px}
section li{margin:0 0 8px}
.disclaimer{display:flex;gap:12px;padding:16px;margin:26px 0;
  background:rgba(245,166,35,.08);border:1px solid rgba(245,166,35,.3);border-radius:12px}
.disclaimer .t{color:var(--amber);font-size:11px;font-weight:700;letter-spacing:1.2px;
  text-transform:uppercase;margin-bottom:6px;
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.disclaimer p{color:var(--dim);margin:0;font-size:14px}
footer.note{margin-top:44px;padding:16px;background:var(--card);
  border:1px solid var(--line);border-radius:12px;color:var(--mute);font-size:13px}
footer.note strong{color:var(--text);display:block;margin-bottom:4px}
.home-links{list-style:none;padding:0;margin:28px 0}
.home-links li{margin:0 0 14px}
.home-links a{display:block;padding:18px 20px;background:var(--card);
  border:1px solid var(--line);border-radius:12px;font-size:17px;font-weight:600}
.home-links a:hover{border-color:var(--cyan);text-decoration:none}
.home-links .sub{display:block;color:var(--mute);font-size:13px;font-weight:400;margin-top:3px}
.foot{margin-top:60px;color:var(--mute);font-size:12px;text-align:center}
""".strip()


def page(title, inner):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark light">
<title>{html.escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<div class="wrap">
{inner}
<div class="foot">BavCheck — independent BMW diagnostics. Not affiliated with BMW AG.</div>
</div>
</body>
</html>
"""


def legal_page(kind, src):
    date = effective_date(src)
    sections = parse_sections(src)
    title = "Privacy Policy" if kind == "privacy" else "Terms of Use"
    parts = [
        '<header class="site"><span class="name">BavCheck</span>'
        '<span class="tag">Premium BMW diagnostics</span></header>',
        f"<h1>{title}</h1>",
        f'<div class="badge">Effective: {html.escape(date)}</div>',
    ]
    if kind == "terms":
        d = disclaimer_text(src)
        if d:
            parts.append(
                '<div class="disclaimer"><div><div class="t">Not professional advice</div>'
                f'<p>{html.escape(d)}</p></div></div>'
            )
    for stitle, sbody in sections:
        parts.append(f"<section><h2>{html.escape(stitle)}</h2>\n        {render_body(sbody)}\n</section>")
    contact = ("For privacy requests — access, deletion, correction, or portability under "
               "GDPR/CCPA — email <a href=\"mailto:bavcheck.app@gmail.com\">bavcheck.app@gmail.com</a>. "
               "We respond within 30 days.") if kind == "privacy" else \
              ("For legal questions or support, contact "
               "<a href=\"mailto:bavcheck.app@gmail.com\">bavcheck.app@gmail.com</a>.")
    label = "Contact us" if kind == "privacy" else "Legal enquiries"
    parts.append(f'<footer class="note"><strong>{label}</strong>{contact}</footer>')
    # Cross-links to the sibling documents. Each page previously offered only "back to
    # index", so a reader on the Privacy Policy had no route to the Terms or to Support
    # without going up a level — and Apple expects the Terms and Privacy Policy to be
    # reachable wherever either is presented.
    sibling = ('<a href="terms.html">Terms of Use</a>' if kind == "privacy"
               else '<a href="privacy.html">Privacy Policy</a>')
    parts.append(
        '<p style="margin-top:28px">'
        '<a href="./">&larr; Back to BavCheck</a>'
        f'<span style="color:var(--mute)"> &nbsp;·&nbsp; </span>{sibling}'
        '<span style="color:var(--mute)"> &nbsp;·&nbsp; </span>'
        '<a href="support.html">Support</a>'
        '</p>'
    )
    return page(f"BavCheck — {title}", "\n".join(parts))


def index_page(priv_date):
    inner = f"""<header class="site"><span class="name">BavCheck</span>
<span class="tag">Premium BMW diagnostics &amp; pre-purchase inspection</span></header>
<h1>Legal &amp; Privacy</h1>
<p style="color:var(--dim);max-width:60ch">BavCheck is an independent iOS app that reads a BMW's
ECU modules over a Bluetooth OBD-II adapter and produces AI-assisted diagnostic and
pre-purchase inspection reports. The documents below govern its use.</p>
<ul class="home-links">
  <li><a href="privacy.html">Privacy Policy
    <span class="sub">What we collect, how it's used, and your GDPR/CCPA rights</span></a></li>
  <li><a href="terms.html">Terms of Use
    <span class="sub">Licence, subscriptions, refunds, disclaimers, and limitations</span></a></li>
  <li><a href="support.html">Support
    <span class="sub">FAQ, troubleshooting, and contact — bavcheck.app@gmail.com</span></a></li>
  <li><a href="mailto:bavcheck.app@gmail.com">Contact &amp; Support
    <span class="sub">bavcheck.app@gmail.com — privacy, legal, and support requests</span></a></li>
</ul>
<p style="color:var(--mute);font-size:13px">Effective: {html.escape(priv_date)}</p>"""
    return page("BavCheck — Legal & Privacy", inner)


def not_found_page():
    inner = """<header class="site"><span class="name">BavCheck</span></header>
<h1>Page not found</h1>
<p style="color:var(--dim)">That page doesn't exist. Head back to the
<a href="./">BavCheck legal home</a>.</p>"""
    return page("BavCheck — Not found", inner)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, help="Path to the BavCheck app repo root")
    args = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    prof = os.path.join(args.app, "ios", "Features", "Profile")
    priv_src = open(os.path.join(prof, "PrivacyPolicyView.swift")).read()
    terms_src = open(os.path.join(prof, "TermsOfUseView.swift")).read()

    outputs = {
        "privacy.html": legal_page("privacy", priv_src),
        "terms.html": legal_page("terms", terms_src),
        "index.html": index_page(effective_date(priv_src)),
        "404.html": not_found_page(),
    }
    for name, content in outputs.items():
        with open(os.path.join(here, name), "w") as f:
            f.write(content)
        print(f"wrote {name} ({len(content):,} bytes)")

    # Sanity: report counts so drift is obvious.
    print(f"privacy sections: {len(parse_sections(priv_src))}, "
          f"terms sections: {len(parse_sections(terms_src))}")


if __name__ == "__main__":
    main()
