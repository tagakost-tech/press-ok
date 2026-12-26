"""The promises of press-ok. Run "python -m unittest" in this folder.

The tests look at the finished files, as a browser would: they press the links of the README files
and measure the drawings in the SVG files. Your own story, in a folder in here, is tested too.
What the program does when something is wrong is in test_mistakes.py.
"""

import contextlib
import hashlib
import html.parser
import io
import itertools
import os
import re
import string
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import NamedTuple

import dots
import press_ok
from window import Table

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / "example" / "story.toml"
STORIES = [EXAMPLE, *sorted(set(HERE.glob("*/story.toml")) - {EXAMPLE})]
SVG = "{http://www.w3.org/2000/svg}"
COLUMNS = range(238, 1013)  # px: how wide the text of a README can be
LAYOUTS = ("wide", "medium", "phone", "tiny")

# Every kind of part, in ways the example doesn't use them. WORD stands wherever words can stand.
LOUD = """
user = "someone"
together = ["one two"]
[main]
title = "WORD"
close = "main"
status = ["WORD", "WORD & \\"more\\""]
below = "main.md"
messages = [{ from = "WORD", text = "WORD" }, { from = "b", text = "b", picture = "tick" }]
lines = [
  { name = "WORD" },
  { big = "WORD", then = "WORD" },
  { alarm = "WORD", huge = true, picture = "cat" },
  { big = "WORD one two", field = "grey" },
  { line = "WORD" },
  { text = "Fish & \\"chips\\", WORD!" },
  { table = [["WORD", "1"], ["b", "WORD"], ["c", "d"]], marked = 2, picture = "cat" },
]
buttons = [{ giant = "WORD", to = "two" }, { text = "giant WORD", to = "two", first = true }]
[main.picture.cat]
alt = '''</p><script>"A & B" \\ 'C' '''
[two]
title = "Two"
status = ["WORD"]
below = "main.md"
pictures = ["tick", "cat"]
lines = [{ alarm = "WORD" }]
buttons = [{ text = "WORD", to = "main" }, { text = "WORD", first = true }]
"""

# All settings that are left. The second button of LOUD leads here.
MORE = """
[three]
title = "Three"
close = "main"
status = ["Ready"]
below = "main.md"
pictures = ["tick", "cat"]
messages = [
  { from = "Shop", text = "Your order has arrived. Please take it home." },
  { from = "Cat", text = "No.", picture = "cat-asleep" },
  { from = "Shop", text = "Then we keep it for another day.", picture = "robot-lean" },
]
lines = [
  { text = "The shop is open again after five years.", gap = 20, free = 30 },
  { table = [["Open", "from nine to five"], ["Closed", "on Sundays"]] },
  { alarm = "Please bring a bag. The bags are all gone.", field = "grey", picture = "robot" },
  { big = "Join us, jolly people, and jump", field = "teal", picture = "shop" },
]
buttons = [{ text = "Jump", to = "four", first = true }, { text = "Off" }]
[three.picture.cat]
wide = { middle = 10, button = 5, drawing = "cat-asleep" }
medium = { left = 90, edge = 4 }
phone = { right = 60, button = 9 }
[three.picture.robot]
rows = { wide = 40, medium = 30, phone = 20 }
[four]
title = "Four"
status = ["Ready", "Steady"]
below = "main.md"
pictures = ["envelope"]
messages = [{ from = "Shop", text = "Anybody there?" }]
lines = [
  { big = "Go", field = "red", huge = true, picture = "robot-form" },
  { text = "One line." },
  { name = "Another line." },
]
buttons = [{ giant = "GO?", to = "main" }, { text = "Not now" }, { text = "Never", to = "two" }]
"""
EVERY = LOUD.replace("WORD", "Yjg, j&j").replace('to = "two", first', 'to = "three", first') + MORE


def story_file(folder, text, below="Hello {user}"):
    """Puts a story into a folder and returns its path."""
    folder = Path(folder)
    (folder / "main.md").write_text(below, encoding="utf-8")
    (folder / "story.toml").write_text(text, encoding="utf-8")
    return folder / "story.toml"


def press(*arguments):
    """Runs the command. Returns its answer to the computer and what it said."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        answer = press_ok.main([str(argument) for argument in arguments])
    return answer, said.getvalue()


def files_in(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class Picture(NamedTuple):
    file: Path
    dark: Path
    share: float
    alt: str
    link: str


class Readme(html.parser.HTMLParser):
    """The window in a README, as rows of pictures."""

    def __init__(self, path):
        super().__init__()
        self.folder, self.rows, self.link, self.tags = path.parent, [[]], None, set()
        self.heights = []
        text = path.read_text(encoding="utf-8")
        self.window, self.below = text.split("\n\n", 1)
        self.feed(self.window)
        self.pictures = [picture for row in self.rows for picture in row]

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.add(tag)
        if tag == "a":
            self.link = attrs["href"]
        elif tag == "source":
            self.dark = attrs["srcset"]
        elif tag == "br":
            self.rows.append([])
        elif tag == "img":
            files, share = (self.folder / attrs["src"], self.folder / self.dark), attrs["width"]
            self.heights.append((attrs.get("height"), *files))
            self.rows[-1].append(Picture(*files, float(share[:-1]), attrs["alt"], self.link))

    def handle_endtag(self, tag):
        if tag == "a":
            self.link = None


class Loop(NamedTuple):
    """One closed line of a drawing: where it is in a column of any width."""

    kind: str  # "letter", "box" or "shape"
    look: tuple  # its colour, top and bottom, px
    left: tuple  # (percent of the column, px)
    right: tuple

    def across(self, column):
        return [percent / 100 * column + px for percent, px in (self.left, self.right)]


def loops_in(root, layout, start, share):
    """All closed lines of one layout in a slice that begins at start % of the column, each with
    the message it belongs to, if any."""

    def walk(element, percent, px, scale, message):
        if element.tag == f"{SVG}svg":
            x = element.get("x", "0")
            percent += float(x[:-1]) * share / 100 if x.endswith("%") else 0
            px += 0 if x.endswith("%") else float(x)
        if move := re.fullmatch(r"translate\((.+)\)scale\((.+)\)", element.get("transform", "")):
            px, scale = px + float(move[1]), float(move[2])
        if element.get("class") in ("a", "f"):
            message = element
        if element.tag == f"{SVG}path" and element.get("fill"):
            for xs, ys in corners(element.get("d")):
                kind = "letter" if element.get("class") == "t" else "shape"
                if kind == "shape" and len(xs) == 4 and max(ys) - min(ys) >= 10:
                    kind = "box"  # lower ones are lines, or dots of a picture
                left, right = (percent, px + min(xs) * scale), (percent, px + max(xs) * scale)
                yield Loop(kind, (element.get("fill"), min(ys), max(ys)), left, right), message
        for child in element:
            yield from walk(child, percent, px, scale, message)

    group = next(g for g in root.iter(f"{SVG}g") if g.get("id") == layout)
    return list(walk(group, start, 0, 1, None))


def corners(path):
    """The corners of each loop in path data that only knows M, m, h, v and z."""
    x = y = 0
    for loop in path.split("z")[:-1]:
        xs, ys = [], []
        for step, numbers in re.findall(r"([Mmhv])([^Mmhv]+)", loop):
            values = [int(number) for number in re.findall(r"-?\d+", numbers)]
            x += values[0] if step in "Mmh" else 0
            y += values[-1] if step in "Mmv" else 0
            xs.append(x)
            ys.append(y)
        yield xs, ys
        x, y = xs[0], ys[0]


def layout_at(column, share, root):
    """The layout a slice shows. Browsers round its width before they look at the rules."""
    limits = [float(px) for px in re.findall(r"max-width:([\d.]+)px", root[0].text)]
    return LAYOUTS[sum(int(column * share / 100 + 0.5) <= limit for limit in limits)]


def badly_placed(rows):
    """Letters that are not on the box they were written on, at any column width. rows are the rows
    of a window: (share of the row in %, SVG) for each slice."""
    for number, row in enumerate(rows, 1):
        start = 0
        for share, svg in row:
            root = ET.fromstring(svg)
            for name in LAYOUTS[:3]:
                columns = [c for c in COLUMNS if layout_at(c, share, root) == name]
                loops = loops_in(root, name, start, share)
                # Everything moves evenly with the width, so what is true at both ends of a layout
                # is true between them.
                for column in (columns[0], columns[len(columns) // 2], columns[-1]):
                    for loop in off_its_box(loops, column):
                        yield f"row {number}, {name}, column {column}: {loop}"
            start += share


def off_its_box(loops, column):
    placed = [(n, loop, message, *loop.across(column)) for n, (loop, message) in enumerate(loops)]
    boxes = [some for some in placed if some[1].kind == "box"]
    for number, loop, message, left, right in placed:
        if loop.kind != "letter":
            continue
        _, top, bottom = loop.look
        under, over = [], []
        for n, box, its_message, a, b in boxes:
            _, high, low = box.look
            if a < right and b > left and high < bottom and low > top and its_message is message:
                (under if n < number else over).append((box.look, a, b))
        if not under or over:
            yield loop
            continue
        look = under[-1][0]
        parts = sorted((a, b) for its_look, a, b in under if its_look == look)
        reach = left
        for a, b in parts:
            reach = max(reach, b) if a <= reach + 0.01 else reach
        beside = parts[0][0] > left + 0.01 or reach < right - 0.01 or left < 0 or right > column
        if beside or not look[1] <= top <= bottom <= look[2]:
            yield loop


class Pages(unittest.TestCase):
    """What the finished files of all stories have in common."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name)
        cls.outs = {}  # {folder with pages: its story}
        for number, path in enumerate([*STORIES, story_file(cls.folder, EVERY)]):
            story = press_ok.Story(path)
            # A text below a window can ask for values that only its owner has. Its window can't.
            hard = [problem for problem in story.problems if "nobody knows what" not in problem]
            assert not hard, hard
            out = cls.folder / f"out{number}"
            press_ok.write(press_ok.files_of(story, out, out / "main"))
            cls.outs[out] = story
        cls.readmes = {
            out: {name: Readme(out / name / "README.md") for name in story.pages}
            for out, story in cls.outs.items()
        }
        cls.pages = [readme for pages in cls.readmes.values() for readme in pages.values()]
        cls.pictures = [picture for page in cls.pages for picture in page.pictures]
        cls.example, *_, cls.every = cls.readmes.values()

    def test_every_page_is_reached_and_leads_on(self):
        for out, pages in self.readmes.items():
            user = self.outs[out].known["user"]
            repo = self.outs[out].known.get("repo", user)
            first = f"https://github.com/{user}" if repo == user else ""
            ways = {}
            for name, page in pages.items():
                links = {picture.link for picture in page.pictures if picture.link}
                host = r"www\.github\.com" if name == "main" and repo != user else r"github\.com"
                place = rf"https://{host}/{user}/{repo}/blob/([a-z0-9_-]+)/README\.md#\1"
                ways[name] = {"main" if to == first else re.fullmatch(place, to)[1] for to in links}
                self.assertTrue(ways[name] - {name}, f"{name} is a dead end")
                text = (out / name / "README.md").read_text(encoding="utf-8")
                self.assertIn(
                    f'<p id="{name}">', text, "a link to this page can't jump to its window"
                )
            seen, new = set(), {"main"}
            while new:
                seen |= new
                new = {to for name in new for to in ways[name]} - seen
            self.assertEqual(seen, {folder.name for folder in out.iterdir() if folder.is_dir()})

    def test_every_button_is_a_link_to_its_page(self):
        for out, pages in self.readmes.items():
            story = self.outs[out]
            for name, page in story.pages.items():
                ways = [page["close"]] if "close" in page else []
                ways += [button["to"] for button in page["buttons"] if "to" in button]
                links = [picture.link for picture in pages[name].pictures if picture.link]
                self.assertEqual(links, [story.address(way, name) for way in ways], name)

    def test_a_page_has_its_full_length_before_its_pictures_are_loaded(self):
        for page in self.pages:
            for height, *files in page.heights:
                self.assertEqual(
                    [ET.parse(file).getroot().get("height") for file in files], [height] * 2
                )

    def test_every_window_looks_as_before(self):
        """If a drawing was changed on purpose, look at the pages and put the new sums here."""
        sums = {
            "example/main": "72c9a502289b",
            "example/move": "864563417bd2",
            "example/sleep": "39fadcb04f53",
            "every/main": "21f3562a950d",
            "every/two": "b059eb149dfb",
            "every/three": "c85f41ab2cc6",
            "every/four": "a04a78f7ce52",
        }
        found = {}
        for story, pages in (("example", self.example), ("every", self.every)):
            for name, page in pages.items():
                files = [file.read_bytes() for picture in page.pictures for file in picture[:2]]
                found[f"{story}/{name}"] = hashlib.sha256(b"".join(files)).hexdigest()[:12]
        self.assertEqual(found, sums)

    def test_the_same_story_gives_the_same_files(self):
        again, other = self.folder / "again", self.folder / "other"
        press(EXAMPLE, again)
        # Another process, because Python shuffles its sets anew in each.
        command = [sys.executable, HERE / "press_ok.py", EXAMPLE, other]
        subprocess.run(
            command, check=True, capture_output=True, env=os.environ | {"PYTHONHASHSEED": "7"}
        )
        self.assertEqual(files_in(again), files_in(other))

    def test_letters_stay_on_what_they_are_written_on(self):
        for page in self.pages:
            with self.subTest(page.folder):
                rows = [[(p.share, p.file.read_text("utf-8")) for p in row] for row in page.rows]
                self.assertEqual(list(badly_placed(rows)), [])

    def test_nothing_ends_where_two_slices_meet(self):
        for page in self.pages:
            for one, other in (row for row in page.rows if len(row) == 2):
                roots = [ET.parse(picture.file).getroot() for picture in (one, other)]
                for name, column in (("wide", 838), ("medium", 582), ("phone", 309)):
                    seam, sides = one.share / 100 * column, []
                    for root, start, share in zip(roots, (0, one.share), (one.share, other.share)):
                        loops = [loop for loop, _ in loops_in(root, name, start, share)]
                        placed = [(loop.look, *loop.across(column)) for loop in loops]
                        over = [
                            some for some in placed if some[1] < seam - 1 and some[2] > seam + 1
                        ]
                        sides.append({(look, int(a + 0.5), int(b + 0.5)) for look, a, b in over})
                    self.assertTrue(sides[0], page.folder)
                    self.assertEqual(*sides, page.folder)

    def test_pictures_in_a_row_fit_together(self):
        for page in self.pages:
            for row in page.rows:
                heights = {ET.parse(file).getroot().get("height") for p in row for file in p[:2]}
                self.assertEqual(len(heights), 1, page.folder)
                self.assertEqual(sum(picture.share for picture in row), 100, page.folder)
        # Any space between two tags would be a gap in the window.
        self.assertFalse(
            [page.folder for page in self.pages if re.search(r">\s+<[^p]", page.window)]
        )

    def test_the_alt_texts_say_every_word_in_order(self):
        for out, pages in self.readmes.items():
            for name, page in pages.items():
                self.assertTrue(all(p.alt or not p.link for p in page.pictures))
                rest = " ".join(picture.alt for picture in page.pictures)
                for words in self.words_of(self.outs[out].pages[name]):
                    before, found, rest = rest.partition(" ".join(words.split()))
                    self.assertTrue(found, f"{page.folder} doesn't say {words!r} after {before!r}")

    @staticmethod
    def words_of(page):
        """All words of a window from top to bottom."""
        words = [words for m in page.get("messages", []) for words in (m["from"], m["text"])]
        words.append(page["title"])
        for line in page["lines"]:
            kinds = ("name", "big", "then", "text", "line", "alarm")
            words += [line[kind] for kind in kinds if kind in line]
            words += [cell for row in line.get("table", []) for cell in row]
        return words + [b.get("giant") or b["text"] for b in page["buttons"]] + page["status"]

    def test_pictures_say_what_they_show(self):
        alt = self.example["main"].pictures[0].alt
        self.assertIn("A grumpy cat lies on the edge of the window.", alt)

    def test_every_svg_follows_the_rules(self):
        for file in {file for picture in self.pictures for file in picture[:2]}:
            text = file.read_text(encoding="utf-8")
            root = ET.fromstring(text)
            self.assertGreater(int(root.get("height")), 0)
            self.assertFalse({"width", "viewBox"} & set(root.keys()), file)
            wide = [element for element in root.iter() if element.get("viewBox")]
            self.assertEqual([element.get("class") for element in wide], ["tiny"], file)
            tags = {element.tag.removeprefix(SVG) for element in root.iter()}
            self.assertLessEqual(tags, {"svg", "style", "g", "path", "use"}, file)
            outside = text.replace('xmlns="http://www.w3.org/2000/svg"', "")
            self.assertNotRegex(outside, r"//|url\(|@import|\son\w+=|href=\"[^#]", file)
            rules = set(re.findall(r"@media\((.*?):", text))
            moves = "animation" in text
            self.assertEqual(
                rules, {"max-width"} | ({"prefers-reduced-motion"} if moves else set())
            )
            self.assertNotIn("infinite", text)
            if moves:
                self.assertIn("(prefers-reduced-motion:reduce){.a,.f{animation:none}}", text)
                self.assertNotIn("display:none", text)

    def test_a_window_changes_its_layout_as_a_whole(self):
        for page in self.pages:
            slices = [(p.share, ET.parse(p.file).getroot()) for p in page.pictures]
            shown = [{layout_at(c, *some) for some in slices} for c in COLUMNS]
            # The narrowest one is the one for phones, squeezed by less than a dot where they meet.
            shown = [layouts - {"tiny"} or {"phone"} for layouts in shown]
            order = [layouts for layouts, _ in itertools.groupby(shown)]
            self.assertEqual(order, [{"phone"}, {"medium"}, {"wide"}], page.folder)
            self.assertEqual({layout_at(275, *some) for some in slices if some[0] == 100}, {"tiny"})

    def test_messages_wait_for_each_other(self):
        text = self.example["move"].pictures[0].file.read_text(encoding="utf-8")
        waits = [int(ms) for ms in re.findall(r"animation-duration:(\d+)ms", text)]
        self.assertEqual(len(waits), 6)  # two messages in three layouts
        self.assertEqual(waits[:2], sorted(set(waits)))

    def test_words_cannot_break_out(self):
        page = self.every["main"]
        self.assertEqual(page.tags, {"p", "a", "picture", "source", "img", "br"})
        alt = " ".join(picture.alt for picture in page.pictures)
        for words in ('Fish & "chips", Yjg', 'j&j & "more"', "</p><script>\"A & B\" \\ 'C'"):
            self.assertIn(words, alt)

    def test_the_readme_of_this_repository_is_up_to_date(self):
        """To make it again: python press_ok.py example/story.toml out --main ."""
        made = self.folder / "out0" / "main"
        for name, content in files_in(made).items():
            self.assertEqual((HERE / name).read_bytes().replace(b"\r\n", b"\n"), content, name)
        self.assertEqual(len(files_in(HERE / "window")), len(files_in(made / "window")))

    def test_the_texts_show_lines_of_the_story(self):
        story = EXAMPLE.read_text(encoding="utf-8")
        for file in EXAMPLE.parent.glob("*.md"):
            for block in re.findall(
                r"```toml\n(.*?)```", file.read_text(encoding="utf-8"), re.DOTALL
            ):
                self.assertIn(block.partition("wide = ")[0], story)

    def test_the_readme_names_every_sign_that_can_be_written(self):
        text = (EXAMPLE.parent / "main.md").read_text(encoding="utf-8")
        signs = re.search(r"these signs .*?: `(.+?)`", text)[1].split()
        known = set.intersection(*(set(dots.LETTERS[font]) for font in ("regular", "bold", "big")))
        plain = {*string.ascii_letters, *string.digits, " ", dots.TIE}
        self.assertEqual(sorted(signs), sorted(known - plain))


class Drawing(unittest.TestCase):
    """What single parts look like."""

    def test_messages_never_cut_the_title(self):
        for title, count in itertools.product(("Cat", "A title with some words"), range(1, 5)):
            page = {"title": title, "status": ["a"], "lines": [{"text": "a"}]}
            page["buttons"] = [{"text": "a"}]
            page["messages"] = [{"from": "Cat", "text": f"Number {n}."} for n in range(count)]
            for band in press_ok.Window(page).slices():
                root = ET.fromstring(band[0].light)
                for name, layout in zip(LAYOUTS, dots.LAYOUTS):
                    loops = loops_in(root, name, 0, 100)
                    letters = [some for some, inside in loops if inside is None]
                    letters = [some for some in letters if some.kind == "letter"]
                    boxes = [some for some, inside in loops if inside is not None]
                    for column, letter, box in itertools.product(layout.shown, letters, boxes):
                        shadow = dots.SHADOW * layout.dot
                        left, right = letter.across(column)
                        a, b = box.across(column)
                        above = box.look[2] + dots.SHADOW <= letter.look[1]
                        self.assertTrue(
                            above or b + shadow <= left or a >= right, (title, count, name, column)
                        )

    def test_the_dotted_line_stays_in_the_button_that_is_chosen(self):
        for chosen in (0, 1):
            buttons = [{"text": "Yes", "to": "main"}, {"text": "No", "to": "main"}]
            buttons[chosen]["first"] = True
            page = {"title": "T", "status": ["a"], "lines": [{"text": "a"}], "buttons": buttons}
            band = next(band for band in press_ok.Window(page).slices() if len(band) == 2)
            line = f'stroke="{dots.COLOURS["first light"][0]}"'
            self.assertEqual([line in part.light for part in band], [chosen == 0, chosen == 1])

    def test_a_table_has_a_strip_only_for_the_hands_that_hold_it(self):
        for layout, holder in itertools.product(dots.LAYOUTS, (None, dots.Picture("cat", {}))):
            table, sheet = Table({"table": [["a", "b"]]}, 0, holder, None), dots.Sheet(layout, [])
            table.draw(sheet, 0)
            self.assertEqual("face" in [shape.colour for shape in sheet.pile], bool(holder))
            letters = [shape for shape in sheet.pile if shape.kind == "letters"]
            top = min(y for shape in letters for loop in shape.parts for _, y in loop)
            self.assertEqual(top - table.above(layout), 3 + 12 * bool(holder))

    def test_words_under_a_picture_are_seen_in_a_column_of_any_width(self):
        """The word moves with the middle of the column, the dot doesn't. The second dot is right of
        the word in the narrowest column and left of it in the widest one."""
        sheet = dots.Sheet(dots.WIDE, [])
        sheet.write("regular", "#", dots.At(50, 0), 20, "OK", dots.At(100, 0))
        for x, y, covers in ((150, 15, False), (235, 15, True), (300, 15, False), (235, 30, False)):
            self.assertEqual(sheet.covers_words(["#"], dots.At(0, x), y), covers, (x, y))

    def test_a_picture_has_to_stay_on_the_page(self):
        cat = dots.Picture("cat", {})
        for layout in dots.LAYOUTS:
            left, right = dots.At(0, 0), dots.At(100, -cat.wide[layout])
            inside = (left, 0, True), (right, 0, True)
            outside = (
                (left - 1, 0, False),
                (right + 1, 0, False),
                (left, -1, False),
                (left, 1, False),
            )
            for place, y, fits in inside + outside:
                sheet = dots.Sheet(layout, [])
                sheet.end = len(cat.rows[layout])
                cat.draw(sheet, place, y)
                self.assertEqual(not sheet.misfits, fits, (layout.name, place, y))

    def test_an_alphabet_with_the_euro_has_the_dollar_and_the_pound(self):
        for name, letters in dots.LETTERS.items():
            if "€" in letters:
                self.assertLessEqual({"$", "£"}, letters.keys(), name)

    def test_neighbours_do_not_grow_together(self):
        for font, words in (("giant", "YES"), ("poster", "YE"), ("big", "YE")):
            owner = {}
            for number, (x, rows) in enumerate(dots.spread(font, words)):
                for (y, row), i in itertools.product(enumerate(rows), range(len(rows[0]))):
                    if row[i] == "#":
                        near = [owner.get((x + i - 1, y + step), number) for step in (-1, 0, 1)]
                        self.assertEqual(near, [number] * 3, (font, words))
                        owner[x + i, y] = number

    def test_a_crooked_drawing_is_named_with_its_first_odd_row(self):
        cases = {
            "loaf\n##\n##\n###": 'line 4: this row of "loaf" has 3 dots, the others have 2.',
            "a b\n## ##\n## #\n## ##": 'line 3: this row of "b" has 1 dots, the others have 2.',
            "a b\n## ##\n##\n## ##": 'line 3: this row of "b" has 0 dots, the others have 2.',
            "loaf\n\nbun\n##": 'line 1: nothing is drawn below "loaf".',
            "loaf\n#?": 'line 2: "?" is no colour.',
        }
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "pictures.txt")
            for drawing, sentence in cases.items():
                file.write_text(drawing, encoding="utf-8")
                with self.assertRaises(SystemExit) as stopped:
                    dots.read_dots(str(file), {"#", "."})
                self.assertEqual(str(stopped.exception), f"{file}, {sentence}")


if __name__ == "__main__":
    unittest.main()
