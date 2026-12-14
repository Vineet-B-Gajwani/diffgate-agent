import sys
from html.parser import HTMLParser
from pathlib import Path


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.refs = []
        self._in_title = False
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        a = dict(attrs)
        if tag == "title":
            self._in_title = True
        if tag == "link" and a.get("href"):
            self.refs.append(a["href"])
        if tag == "script" and a.get("src"):
            self.refs.append(a["src"])
        if tag == "img" and a.get("src"):
            self.refs.append(a["src"])
        if tag == "a" and a.get("href") and not a["href"].startswith(("http", "#", "mailto:")):
            self.refs.append(a["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


errors = []
root = Path(".")
pages = list(root.glob("*.html"))
if not pages:
    errors.append("no .html file found")

for page in pages:
    parser = Page()
    parser.feed(page.read_text(encoding="utf-8"))
    if not parser.title.strip():
        errors.append(f"{page.name}: missing or empty <title>")
    for needed in ("html", "head", "body"):
        if needed not in parser.tags:
            errors.append(f"{page.name}: missing <{needed}>")
    for ref in parser.refs:
        if not (root / ref.split("?")[0]).exists():
            errors.append(f"{page.name}: references missing file '{ref}'")

for css in root.glob("*.css"):
    text = css.read_text(encoding="utf-8")
    if text.count("{") != text.count("}"):
        errors.append(f"{css.name}: unbalanced braces")

for js in root.glob("*.js"):
    text = js.read_text(encoding="utf-8")
    for open_, close in ("()", "{}", "[]"):
        if text.count(open_) != text.count(close):
            errors.append(f"{js.name}: unbalanced '{open_}{close}'")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print("all tests passed")