"""Turns a story, one text file, into windows that people can click through on GitHub.

    python press_ok.py example/story.toml out

writes one folder per page, with README.md and the pictures of its window. Each folder is one branch
of the repository. out/look.html shows all pages in an ordinary browser before anything is online.
"""

import argparse
import base64
import html
import json
import re
import sys
import tomllib
from contextlib import suppress
from functools import cache
from pathlib import Path

from dots import LETTERS, PICTURES, TIE
from slices import MARK, Window

# What may stand in a story, and what kind of thing it is.
KINDS = {str: "words in quotes", int: "a whole number", bool: "true or false"}
KINDS |= {list: "a list in [ ]", dict: "settings in { }"}
PAGE = {"title": str, "status": list, "below": str, "lines": list, "buttons": list}
PAGE_MAY = {"close": str, "messages": list, "pictures": list, "picture": dict, "together": list}
FIELD = {"field": str, "picture": str, "huge": bool}
LINES = {  # kind of line: what it needs, and what it may have
    "name": ({"name": str}, {"gap": int}),
    "big": ({"big": str}, {"gap": int, "then": str}),
    "text": ({"text": str}, {"gap": int, "free": int}),
    "line": ({"line": str}, {"gap": int}),
    "alarm": ({"alarm": str}, FIELD),
    "table": ({"table": list}, {"gap": int, "marked": int, "picture": str}),
}
BUTTONS = {
    "giant": ({"giant": str, "to": str}, {}),
    "text": ({"text": str}, {"to": str, "first": bool}),
}
SCREENS = ("wide", "medium", "phone")
PICTURE = {"alt": str, "rows": dict, **dict.fromkeys(SCREENS, dict)}
SIDES, FLOORS = ("left", "middle", "right"), ("edge", "button")
PLACE = {**dict.fromkeys(SIDES + FLOORS, int), "drawing": str}
NOT_SHOWN = {"to", "close", "below", "picture", "pictures", "field", "together"}

PAGE_NAME = r"(?!(?:con|prn|aux|nul|com\d|lpt\d)$)[a-z0-9][a-z0-9_-]*"  # a branch and a folder
GITHUB_NAME = r"[A-Za-z0-9._-]+"
FEW = 10  # letters: a last word shorter than this looks lost on a line of its own


class Story:
    """The story, the windows and texts it makes, and every mistake that is found in it."""

    def __init__(self, path, values=None):
        self.path, self.problems = path, []
        self.windows, self.texts = {}, {}
        self.source = self.read(path)
        data = self.parse(tomllib.loads, path, self.source)
        self.pages = {name: page for name, page in data.items() if isinstance(page, dict)}
        self.known = {name: words for name, words in data.items() if isinstance(words, str)}
        self.known.setdefault("repo", self.known.get("user"))  # a profile is named like its user
        self.known |= {f"picture:{name}": "\n".join(rows) for name, rows in PICTURES.items()}
        self.known |= {f"page:{name}": self.address(name) for name in self.pages}
        if values:
            self.known |= self.parse(json.loads, values, self.read(values))
        if data or not self.problems:
            self.check(data)

    def read(self, path):
        try:
            return path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            self.problems.append(f"{path}: this file is not saved as UTF-8.")
        except OSError:
            self.problems.append(f"{path}: this file is missing or can't be opened.")
        return ""

    def parse(self, loads, path, text):
        try:
            data = loads(text) if text else {}
        except ValueError as error:
            hint = "Often a quote or a comma is missing there or in the line above."
            self.problems.append(f"{path}: something is written wrong. {error}. {hint}")
            return {}
        if not isinstance(data, dict):
            self.problems.append(f"{path}: this has to be names and values in {{ }}.")
            return {}
        return data

    def address(self, page, start=""):
        """A page is opened as a file, the README of the branch with its name. GitHub shows a file at
        once and then jumps to the place named at the end of the address. A branch without a file
        starts with the list of its files, and on a phone that list hides the window for seconds.
        The first page of a profile is the page of its user.

        From the front of a repository, its first page, the way goes through www. Then the browser
        loads the next page afresh. Otherwise GitHub first keeps the place the reader had scrolled
        to, and that is far below the window."""
        user, repo = self.known.get("user"), self.known["repo"]
        if page == "main" and repo == user:
            return f"https://github.com/{user}"
        www = "www." if start == "main" and repo != user else ""
        return f"https://{www}github.com/{user}/{repo}/blob/{page}/README.md#{page}"

    # ------------------------------------------------------------ mistakes

    def wrong(self, page, near, sentence, setting=""):
        """Notes down a mistake on a page. near is what the line says that it is in: a setting as
        (name, value), something from a list, or words. setting is what the line belongs to. With
        near empty it is the line where that begins."""
        line = self.line_of(page, near, setting)
        self.problems.append(f"{self.path}, line {line}, page {page}: {sentence}.")

    def line_of(self, page, near, setting):
        """The first line that says exactly this, or else the first one that looks like it."""
        inside, lines = False, []
        for number, line in enumerate(self.source.split("\n"), 1):
            if heading := re.fullmatch(r"\[([^],]+)\]\s*(#.*)?", line):
                inside = f"{heading[1]}.".replace('"', "").startswith(f"{page}.")
            lines += [(number, line)] * inside
        begins = [n for n, (_, line) in enumerate(lines) if line.lstrip().startswith(setting)]
        lines = lines[begins[0] if begins else 0 :]
        exact, like = spelled(near), str(near).replace(TIE, " ")
        if isinstance(near, tuple):
            exact, like = spelled(dict([near]))[1:-1], f"{near[0]} ="
        found = [(near != "" and exact not in says(line), like not in line, n) for n, line in lines]
        return min(found, default=[1])[-1]

    def settings(self, page, what, found, needed, may):
        """Is everything there, known and of the right kind?"""
        if not isinstance(found, dict):
            return self.wrong(page, found, f"{what} has to stand in {{ }}")
        for name in [name for name in needed if name not in found]:
            self.wrong(page, found, f'{what} has no "{name}"')
        for name, value in found.items():
            here, kind = (name, value), (needed | may).get(name)
            if not kind:
                self.wrong(page, here, f'{what} has a setting "{name}" that nobody knows')
            elif type(value) is not kind:
                self.wrong(page, here, f'"{name}" has to be {KINDS[kind]}')
            elif value == [] or isinstance(value, str) and not value.strip():
                self.wrong(page, here, f'"{name}" is empty')
            elif kind is int and value < 0:
                self.wrong(page, here, f'"{name}" is less than nothing')
            elif name == "picture" and kind is str:
                self.pictures(page, [value])
        return None

    def one_of(self, page, what, found, kinds):
        """Checks a line or a button, which is named after what it consists of."""
        named = [kind for kind in kinds if isinstance(found, dict) and kind in found]
        if len(named) != 1:
            return self.wrong(page, found, f"{what} needs exactly one of {', '.join(kinds)}")
        return self.settings(page, f'a "{named[0]}"', found, *kinds[named[0]])

    def pictures(self, page, names):
        for name in names:
            if not isinstance(name, str) or name not in PICTURES:
                self.wrong(page, name, f'there is no picture "{name}" in pictures.txt')

    def check(self, data):
        for name in data.keys() - self.pages.keys() - {"together"}:
            if not are_texts([data[name]]):
                self.problems.append(f'{self.path}: "{name}" has to be words in quotes.')
        for name in ("user", "repo"):
            if not re.fullmatch(GITHUB_NAME, str(data.get(name, "" if name == "user" else "-"))):
                self.problems.append(f'{self.path}: "{name}" has to be a name as GitHub knows it.')
        together = data.get("together", [])
        if not are_texts(together):
            self.problems.append(f'{self.path}: "together" has to be a list of texts in quotes.')
            together = []
        if "main" not in self.pages:
            self.problems.append(f"{self.path}: the first page has to be called [main].")
        sound = {name: page for name, page in self.pages.items() if self.check_page(name, page)}
        for name, page in sound.items():
            words = tied(page, together + page.get("together", []))
            if self.check_letters(name, words):
                self.draw(name, words)
        self.check_ways(sound)

    def check_page(self, name, page):
        """Can the window of this page be drawn? Also fills in the text below it."""
        before = len(self.problems)
        if not re.fullmatch(PAGE_NAME, name):
            sentence = "a page is a folder and a branch, so its name is small letters and digits"
            self.wrong(name, name, sentence)
        self.settings(name, "the page", page, PAGE, PAGE_MAY)
        if len(self.problems) > before:
            return False
        if not are_texts(page["status"], most=2):
            self.wrong(name, "", '"status" needs one or two texts in quotes', "status")
        if not are_texts(page.get("together", [])):
            self.wrong(name, "", '"together" has to be a list of texts in quotes', "together")
        self.pictures(name, page.get("pictures", []))
        for message in page.get("messages", []):
            self.settings(name, "a message", message, {"from": str, "text": str}, {"picture": str})
        for line in page["lines"]:
            self.check_line(name, line)
        for button in page["buttons"]:
            self.one_of(name, "a button", button, BUTTONS)
            if isinstance(button, dict):
                self.leads_to(name, "to", button)
        self.leads_to(name, "close", page)
        kinds = [isinstance(button, dict) and "giant" in button for button in page["buttons"]]
        giants = [n for n, giant in enumerate(kinds) if giant]
        if len(page["buttons"]) > 2 and 0 not in giants or max(giants, default=0) > 0:
            sentence = "there is room for two buttons, or for a giant one with others below it"
            self.wrong(name, "", sentence, "buttons")
        for picture, settings in page.get("picture", {}).items():
            self.check_picture(name, picture, settings)
        sound = len(self.problems) == before
        self.texts[name] = self.fill_in(self.path.parent / page["below"])
        return sound

    def check_line(self, page, line):
        before, kinds = len(self.problems), LINES
        if isinstance(line, dict) and "big" in line and line.keys() & FIELD.keys():
            kinds = LINES | {"big": ({"big": str}, FIELD)}
            if "field" not in line:
                self.wrong(page, line, 'this needs a coloured field, for example field = "teal"')
        self.one_of(page, "a line", line, kinds)
        if len(self.problems) > before:
            return
        if line.get("field", "red") not in ("red", "teal", "grey"):
            self.wrong(page, line, "a field is red, teal or grey")
        rows = line.get("table", [])
        for row in rows:
            if not are_texts(row, 2, 2):
                self.wrong(page, row, "every row of a table needs two texts in quotes")
        if line.get("marked", 0) > len(rows):
            self.wrong(page, ("marked", line["marked"]), "the table has no row with that number")

    def leads_to(self, page, name, found):
        to = found.get(name, "main")
        if isinstance(to, str) and to not in [*self.pages, "main"]:
            self.wrong(page, (name, to), f'there is no page "{to}"')

    def check_picture(self, page, picture, settings):
        before = len(self.problems)
        self.pictures(page, [picture])
        self.settings(page, "a picture", settings, {}, PICTURE)
        if len(self.problems) > before:
            return
        self.settings(page, "rows", settings.get("rows", {}), {}, dict.fromkeys(SCREENS, int))
        for screen in SCREENS:
            place = settings.get(screen, {"left": 0, "edge": 0})
            self.settings(page, f'"{screen}"', place, {}, PLACE)
            self.pictures(page, [place.get("drawing", picture)])
            if any(len(place.keys() & set(some)) != 1 for some in (SIDES, FLOORS)):
                self.wrong(page, place, "a place is left, middle or right, and edge or button")

    def check_letters(self, page, words):
        known = LETTERS["regular"].keys() & LETTERS["bold"].keys() & LETTERS["big"].keys()
        strange = {letter: text for text in texts_in(words) for letter in set(text) - known}
        for letter, text in sorted(strange.items()):
            sentence = f'"{letter}" has to be drawn in letters.txt, in regular, bold and big'
            self.wrong(page, text, sentence)
        return not strange

    def draw(self, name, page):
        window = self.windows[name] = Window(page)
        for misfit in dict.fromkeys(misfit for misfit, _ in window.misfits):
            screens = dict.fromkeys(on.screens for some, on in window.misfits if some == misfit)
            setting, near, sentence = misfit
            self.wrong(name, near, f"{sentence} on {' and '.join(screens)}", setting)

    def check_ways(self, sound):
        """Every page has to be reached from the first one, and to lead on to another one."""
        ways = {}
        for name, page in sound.items():
            ways[name] = {
                link["to"]
                for link in [*page["buttons"], {"to": page.get("close", name)}]
                if "to" in link
            }
            if not ways[name] - {name}:
                self.wrong(name, "", "nothing on this page leads to another one", "buttons")
        seen, new = set(), {"main"}
        while new:
            seen |= new
            new = {to for name in new for to in ways.get(name, [])} - seen
        for name in self.pages if len(sound) == len(self.pages) else []:
            if name not in seen:
                self.wrong(name, name, "nothing leads to this page")

    def fill_in(self, path):
        """The text under a window, with a value for each {name}. {{name}} comes out as {name}."""
        text = self.read(path)

        def value(found):
            if found[1]:
                return found[1]
            if found[2] not in self.known:
                line = text.count("\n", 0, found.start()) + 1
                self.problems.append(f"{path}, line {line}: nobody knows what {found[0]} is.")
            return str(self.known.get(found[2]))

        return re.sub(r"\{(\{[\w:.-]+\})\}|\{([\w:.-]+)\}", value, text)


def spelled(thing):
    """Something from a story as Python writes it, with nothing but single spaces in its texts."""
    return " ".join(re.sub(r"\\[nrt]|\\xa0", " ", repr(thing)).split())


@cache
def says(line):
    """What a line of a story says by itself, or nothing if it is only a part of something."""
    for words in (line, f"things = [{line}\n]"):
        with suppress(ValueError):
            return spelled(tomllib.loads(words))
    return ""


def are_texts(things, least=0, most=99):
    fine = isinstance(things, list) and least <= len(things) <= most
    return fine and all(isinstance(thing, str) and thing.strip() for thing in things)


def tied(thing, together, name=""):
    """The same page with single spaces between its words, and with ties where words should stay on
    one line: in the phrases that the story names, and before a short last word."""
    if isinstance(thing, dict):
        return {key: tied(value, together, key) for key, value in thing.items()}
    if isinstance(thing, list):
        return [tied(value, together, name) for value in thing]
    if not isinstance(thing, str) or name in NOT_SHOWN:
        return thing
    words = " ".join(thing.split())
    for phrase in sorted(together, key=len, reverse=True):
        words = words.replace(phrase, phrase.replace(" ", TIE))
    before, _, last = words.rpartition(" ")
    return f"{before}{TIE}{last}" if before and TIE not in last and len(last) < FEW else words


def texts_in(thing):
    """Every text that is drawn in a window."""
    if isinstance(thing, dict):
        shown = [value for name, value in thing.items() if name not in NOT_SHOWN]
        return [text for value in shown for text in texts_in(value)]
    if isinstance(thing, list):
        return [text for value in thing for text in texts_in(value)]
    return [thing] if isinstance(thing, str) else []


# ---------------------------------------------------------------- pages

LOOK = f"""<!DOCTYPE html>{MARK}
<html lang="en"><head><meta charset="utf-8"><title>Press through it</title>
<meta name="viewport" content="width=device-width, initial-scale=1">"""
LOOK += """
<style>
:root { --page: #ffffff; --text: #1f2328; --line: #d1d9e0; --link: #0969da; --code: #f6f8fa }
.dark { --page: #0d1117; --text: #f0f6fc; --line: #3d444d; --link: #4493f8; --code: #151b23 }
body { margin: 0; background: var(--page); color: var(--text); font: 16px/1.5 system-ui, sans-serif }
.bar { display: flex; flex-wrap: wrap; gap: 16px; padding: 10px 16px }
.bar { border-bottom: 1px solid var(--line) }
.bar a, .bar button { color: var(--link); background: none; border: 0; font: inherit }
.bar button { margin-left: auto; cursor: pointer }
article { max-width: 846px; margin: 24px auto }
@media (max-width: 900px) { article { margin: 24px } }
@media (max-width: 500px) { article { margin: 24px 33px } }
pre { padding: 16px; background: var(--code); white-space: pre-wrap; overflow-wrap: anywhere }
</style></head><body>
"""
LOOK_END = """<script>
const pages = [...document.querySelectorAll("article")];
const show = name => {
  const found = pages.find(page => page.id === "page-" + name) || pages[0];
  for (const page of pages) page.hidden = page !== found;
  scrollTo(0, 0);
};
const paint = dark => {
  document.documentElement.classList.toggle("dark", dark);
  for (const source of document.querySelectorAll("source")) source.media = dark ? "all" : "not all";
  document.querySelector(".bar button").textContent = dark ? "Light" : "Dark";
};
document.addEventListener("click", event => {
  const link = event.target.closest("a");
  if (!link) return;
  event.preventDefault();
  show(link.hash.slice(1));
  // A locked frame allows no new address. The page has changed all the same.
  try { history.pushState(null, "", link.hash); } catch {}
});
addEventListener("popstate", () => show(location.hash.slice(1)));
document.querySelector(".bar button").addEventListener("click", () =>
  paint(!document.documentElement.classList.contains("dark")));
paint(matchMedia("(prefers-color-scheme: dark)").matches);
show(location.hash.slice(1));
</script></body></html>
"""


def window_html(name, bands, address, source):
    """The window as one paragraph of pictures. address(page) is where a link leads, source(slice,
    shade) where a picture is. Any space between two tags would show as a gap in the window. The
    heights give the page its full length before the pictures are there. On a page that is too short
    the browser can't scroll down to the window. The place to jump to has the name of the page. With
    the same name everywhere, GitHub would only jump on the first page."""
    rows = []
    for band in bands:
        row = ""
        for part in band:
            alt = html.escape(part.alt.replace(TIE, " "))
            picture = (
                f'<picture><source media="(prefers-color-scheme: dark)" srcset="{source(part, "dark")}">'
                f'<img src="{source(part, "light")}" width="{part.share:g}%" height="{part.height}" '
                f'align="top" alt="{alt}">'
                "</picture>"
            )
            row += f'<a href="{address(part.to)}">{picture}</a>' if part.to else picture
        rows.append(row)
    return f'<p id="{name}">{"<br>".join(rows)}</p>'


def look_html(story, windows):
    """All pages in one file that needs no network."""

    def data(part, shade):
        code = base64.b64encode(getattr(part, shade).encode()).decode()
        return f"data:image/svg+xml;base64,{code}"

    names = sorted(story.pages, key=lambda name: name != "main")
    links = "".join(f'<a href="#{name}">{name}</a>' for name in names)
    out = [LOOK, f'<nav class="bar">{links}<button type="button">Dark</button></nav>\n']
    for name in names:
        window = window_html(name, windows[name], lambda page: f"#{page}", data)
        text = html.escape(story.texts[name])
        out.append(f'<article id="page-{name}">{window}\n<pre>{text}</pre></article>\n')
    return "".join([*out, LOOK_END])


def files_of(story, out, first):
    """{path: text} of everything there is to write. first is the folder of the first page."""
    files, windows = {}, {name: list(window.slices()) for name, window in story.windows.items()}
    for name, bands in windows.items():
        folder = first if name == "main" else out / name
        for part in (part for band in bands for part in band):
            files[folder / "window" / f"{part.name}-light.svg"] = part.light
            files[folder / "window" / f"{part.name}-dark.svg"] = part.dark
        window = window_html(
            name,
            bands,
            lambda page, start=name: story.address(page, start),
            lambda part, shade: f"window/{part.name}-{shade}.svg",
        )
        files[folder / "README.md"] = f"{MARK}\n{window}\n\n{story.texts[name]}"
    files[out / "look.html"] = look_html(story, windows)
    return files


def is_ours(path):
    return MARK.encode() in path.read_bytes()[:200]


def write(files):
    """Writes the files, unless one of them would replace a file that somebody else made. Slices
    that only an older story needed go. Returns sentences about what stands in the way."""
    if foreign := [path for path in files if path.exists() and not is_ours(path)]:
        return [f"{path}: press-ok didn't write this file, so it stays." for path in foreign]
    for folder in {path.parent for path in files if path.suffix == ".svg"}:
        for old in set(folder.glob("*.svg")) - files.keys():
            if is_ours(old):
                old.unlink()
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    return []


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Makes windows for GitHub from a story.")
    parser.add_argument("story", type=Path, help="the text file with your words")
    parser.add_argument("out", type=Path, help="the folder for the pages")
    parser.add_argument("--values", type=Path, help="a JSON file with more values for the texts")
    parser.add_argument("--main", type=Path, help="another folder for the first page")
    given = parser.parse_args(arguments)
    story = Story(given.story, given.values)
    problems = story.problems
    if not problems:
        try:
            problems = write(files_of(story, given.out, given.main or given.out / "main"))
        except OSError as error:
            sys.exit(f"{error.filename}: this can't be written. {error.strerror}.")
    if problems:
        print(*dict.fromkeys(problems), "Nothing was written.", sep="\n", file=sys.stderr)
        return 1
    look = (given.out / "look.html").resolve()
    print(f"{len(story.pages)} pages are in {given.out}. Open {look} and press.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
