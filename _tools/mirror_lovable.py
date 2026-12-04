"""Mirror the server-rendered Lovable portfolio into a static GitHub Pages site.

One-time migration tool (2026-12-03). After this, the HTML in this repo is the
source of truth; edit it directly. Re-running overwrites the pages with whatever
Lovable serves at the time.

Usage (from the repo root):  python _tools/mirror_lovable.py
Jekyll skips folders that start with "_", so this script is not published.
"""
import re
import sys
import urllib.request
from pathlib import Path

SRC = "https://tmaiconsultant.lovable.app"
BASE = "/portfolio"  # GitHub Pages project path: striker9000.github.io/portfolio/
SITE_URL = "https://striker9000.github.io" + BASE
ROUTES = ["", "sip", "sip-progress", "boards", "projects", "publications", "resume", "contact"]
RESUME_PDF = "https://striker9000.github.io/resume/TyMoore_Resume.pdf"
LINKEDIN = "https://www.linkedin.com/in/tyshaun-moore-b487ba282"
ROOT = Path(__file__).resolve().parent.parent

# Mobile "Menu" button: the React handler is gone, so toggle the nav with plain JS.
MENU_JS = """<script>(function(){var b=document.querySelector('[aria-label="Toggle menu"]'),n=document.querySelector('header nav');if(!b||!n)return;b.setAttribute('aria-expanded','false');b.addEventListener('click',function(){var closed=n.classList.toggle('hidden');b.setAttribute('aria-expanded',String(!closed));n.style.cssText=closed?'':'display:flex;flex-direction:column;align-items:flex-start;gap:1rem;position:absolute;top:4rem;left:0;right:0;padding:1rem 1.5rem;background:var(--background);border-bottom:1px solid var(--border)';});})();</script>"""

# The Lovable form posted to a Formspree placeholder and never worked. Static host: point to LinkedIn.
CONTACT_CARD = (
    '<div class="mt-12 rounded-2xl border border-border bg-card p-8 md:p-10 space-y-5">'
    '<h2 class="font-display text-2xl font-semibold">Send a message</h2>'
    '<p class="text-muted-foreground">The fastest way to reach me is a LinkedIn message.</p>'
    f'<a href="{LINKEDIN}" class="inline-flex items-center gap-2 rounded-md bg-primary px-5 py-3 '
    'text-sm font-medium text-primary-foreground hover:opacity-90 transition">Message me on LinkedIn</a>'
    "</div>"
)


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "portfolio-mirror"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def save(rel: str, data: bytes) -> None:
    p = ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)


def route_href(m: re.Match) -> str:
    path = m.group(2).strip("/")
    return f'{m.group(1)}="{BASE}/{path + "/" if path else ""}"'


def convert(html: str, images: dict) -> str:
    html = re.sub(r"<script\b.*?</script>", "", html, flags=re.S)  # analytics + React hydration
    html = re.sub(r'<link rel="modulepreload"[^>]*/>', "", html)
    html = re.sub(r'href="/assets/styles-[^"]+\.css"', f'href="{BASE}/assets/styles.css"', html)

    def img(m):
        images[m.group(1)] = Path(m.group(1)).name
        return f'src="{BASE}/img/{Path(m.group(1)).name}"'

    html = re.sub(r'src="(/__l5e/assets-v1/[^"]+)"', img, html)
    html = html.replace('href="/resume.pdf"', f'href="{RESUME_PDF}"')
    html = html.replace(f'href="{SRC}/', 'href="/')  # self links to the old host
    routes = "|".join(re.escape(r) for r in ROUTES if r)
    html = re.sub(rf'(href)="(/(?:{routes})?)"', route_href, html)
    html = re.sub(r'content="https://storage\.googleapis\.com/[^"]+"', f'content="{SITE_URL}/og.png"', html)
    # Ty: no em/en dashes. Title-style text gets " | ", sentences get a comma.
    pipe = lambda m: m.group(0).replace(" — ", " | ")
    html = re.sub(r"<title>.*?</title>|<h1\b.*?</h1>|(?:og|twitter):title\" content=\"[^\"]*\"", pipe, html, flags=re.S)
    html = html.replace(" — ", ", ").replace("—", ", ").replace("–", "-")
    html = html.replace(f'<link rel="canonical" href="{BASE}/', f'<link rel="canonical" href="{SITE_URL}/')
    html = re.sub(r'<form class="mt-12.*?</form>', CONTACT_CARD, html, flags=re.S)
    html = html.replace("LinkedIn or GitHub, or send a message with the contact form", "LinkedIn or GitHub")
    return html.replace("</body>", MENU_JS + "</body>")


def main() -> int:
    images: dict = {}
    og = None
    for r in ROUTES:
        raw = fetch(f"{SRC}/{r}").decode("utf-8")
        og = og or re.search(r'property="og:image" content="([^"]+)"', raw)
        out = convert(raw, images)
        assert "<script type=\"module\"" not in out and "/__l5e/" not in out, r
        assert "—" not in out and "–" not in out, r
        save(f"{r}/index.html" if r else "index.html", out.encode("utf-8"))
        print("page", r or "/")
    css = re.search(r'href="(/assets/styles-[^"]+\.css)"', fetch(SRC + "/").decode())
    save("assets/styles.css", fetch(SRC + css.group(1)))
    for src, name in images.items():
        save(f"img/{name}", fetch(SRC + src))
        print("img", name)
    if og:
        save("og.png", fetch(og.group(1)))
    save("404.html", (ROOT / "index.html").read_bytes().replace(b"<title>", b"<title>Not found | ", 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
