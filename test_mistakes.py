"""What press-ok does with a story that has mistakes in it, and with files that are not its own."""

import contextlib
import itertools
import re
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import press_ok
from test_press_ok import EVERY, EXAMPLE, LOUD, Readme, badly_placed, files_in, press, story_file

CAT, PLACE = 'pictures = ["cat"]', "[main.picture.cat]\n"  # lines of the example


def places_in(data):
    """Every place in a story where a value stands."""
    for key in data if isinstance(data, dict) else range(len(data)):
        yield data, key
        if isinstance(data[key], (dict, list)):
            yield from places_in(data[key])


class LongWords(unittest.TestCase):
    def test_what_is_too_long_is_named_or_fits(self):
        parts, results = LOUD.split("WORD"), set()
        for place in range(1, len(parts)):  # one long word, everywhere in turn
            for word in ("Wmmmmmmmmmmmmm", "Donaudampfschifffahrtsgesellschaft"):
                text = "a".join(parts[:place]) + word + "a".join(parts[place:])
                results.add(self.stopped(word, text))
        self.assertEqual(results, {True, False})

    def stopped(self, word, text):
        """Does this story stop the program? If not, all its letters have to be in their places."""
        with tempfile.TemporaryDirectory() as folder:
            story = press_ok.Story(story_file(folder, text))
            for problem in story.problems:
                self.assertRegex(problem, rf"line \d+, page \w+: .*{word}.* doesn't fit \w+ the ")
        for window in story.windows.values() if not story.problems else []:
            rows = [[(part.share, part.light) for part in band] for band in window.slices()]
            self.assertEqual(list(badly_placed(rows)), [])
        return bool(story.problems)


class Mistakes(unittest.TestCase):
    CHANGES = (  # what is wrong in the example, words from the sentence, and what is in the line it names
        ('to = "move"', 'to = "mvoe"', 'there is no page "mvoe"', '"mvoe"'),
        ('close = "sleep"', 'close = "bed"', 'there is no page "bed"', "close"),
        (CAT, 'pictures = ["dog"]', 'there is no picture "dog"', "pictures"),
        (
            "  { line = \"You can't",
            "  # ¿\n  { line = \"¿You can't",
            '"¿" has to be drawn in letters.txt, in regular, bold and big',
            "¿You",
        ),
        ("[sleep]", "[con]", "small letters and digits", "[con]"),
        ("[sleep]", "[aux]", "small letters and digits", "[aux]"),
        ("[sleep]", "[nul]", "small letters and digits", "[nul]"),
        ("[sleep]", "[com1]", "small letters and digits", "[com1]"),
        ("[sleep]", "[-a]", "small letters and digits", "[-a]"),
        ("[sleep]", "[Sleep]", "small letters and digits", "[Sleep]"),
        ("[sleep]", '["sl/eep"]', "small letters and digits", "sl/eep"),
        ("There is a cat", "There · is a cat", '"·" has to be drawn in letters.txt', "·"),
        ('{ giant = "AGAIN", to = "main" }', '{ giant = "AGAIN" }', 'no "to"', "AGAIN"),
        (', to = "sleep", first = true', "", "leads to another one", "buttons"),
        ("marked = 2", "marked = 3", "no row with that number", "marked = 3"),
        ("marked = 2", "marked = -1", '"marked" is less than nothing', "marked = -1"),
        ("marked = 2", "marcked = 2", '"marcked" that nobody knows', "marcked"),
        ('["Cats now", "2"]', '["Cats now", 2]', "two texts in quotes", "Cats now"),
        ('title = "Keyboard"\nclose = "main"', 'close = "main"', 'no "title"', "[sleep]"),
        (
            '[move]\ntitle = "Keyboard"',
            '[move] # [a]\ntitle = ""',
            '"title" is empty',
            'title = ""',
        ),
        ('["cat-asleep"]', "[]", '"pictures" is empty', "pictures"),
        ('{ name = "Good choice." }', '{ name = " " }', '"name" is empty', 'name = " "'),
        ('{ text = "Undo" }', "{text=''}", '"text" is empty', "{text=''}"),
        ('["Asleep", "Purring"]', '["a", "b", "c"]', "one or two texts", "status"),
        ('["Asleep", "Purring"]', '["Asleep", " "]', "one or two texts", "status"),
        ('below = "sleep.md"', 'below = "sleep.md"\ntogether = [5]', "list of texts", "together"),
        ('{ big = "There', '{ bgi = "There', "exactly one of name, big", "bgi"),
        ('keyboard." }', 'keyboard.", huge = true }', "needs a coloured field", "huge = true"),
        ('picture = "cats"', 'field = "blue"', "a field is red, teal or grey", "blue"),
        ('picture = "cats"', 'picture = "left"', 'no picture "left"', 'picture = "left"'),
        ('to = "sleep" }', 'to = "sleep", first = 1 }', "true or false", "first = 1"),
        ('to = "sleep" }', 'to = "sleep" }, { text = "a" }', "room for two buttons", "buttons"),
        ('{ text = "Let it sleep"', '{ giant = "a"', "room for two buttons", "buttons"),
        (PLACE, f"{PLACE}big = {{ edge = 1 }}\n", '"big" that nobody knows', "big = { edge"),
        (PLACE, f"{PLACE}wide = {{ right = 86 }}\n", "and edge or button", "wide = "),
        (
            PLACE,
            f'{PLACE}wide = {{ right = 86, edge = 2, drawing = "dog" }}\n',
            'there is no picture "dog"',
            "drawing",
        ),
        (
            PLACE,
            f"{PLACE}wide = {{ left = 5, edge = 0 }}\n",
            'the picture "cat" sticks out of the page on big screens',
            "pictures",
        ),
        (
            PLACE,
            f"{PLACE}phone = {{ right = 100, edge = 2000 }}\n",
            'the picture "cat" sticks out of the page on phones',
            "pictures",
        ),
        ('alt = "The cat is', 'atl = "The cat is', '"atl" that nobody knows', "atl"),
        ('user = "', 'user = "a b', "a name as GitHub knows it", None),
        ('user = "', 'year = 2026\nuser = "', '"year" has to be words in quotes', None),
        ("[main.picture", "[main.pictures", "something is written wrong", None),
        ('"Moved", ', '"Moved, ', "a quote or a comma is missing there or in the line above", None),
    )

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for file in EXAMPLE.parent.iterdir():
            (self.folder / file.name).write_bytes(file.read_bytes())
        self.path = self.folder / "story.toml"
        self.text = self.path.read_text(encoding="utf-8")

    def change(self, *changes):
        """Writes the story with some words replaced by others. Returns its lines."""
        text = self.text
        for old, new in changes:
            self.assertIn(old, text)
            text = text.replace(old, new, 1)
        self.path.write_text(text, encoding="utf-8")
        return text.split("\n")

    def refused(self, *more):
        """What the command says. It has to refuse, in sentences, and write nothing."""
        out = self.folder / "out"
        answer, said = press(self.path, out, *more)
        self.assertEqual(answer, 1, said)
        self.assertFalse(out.exists())
        for line in said.splitlines():
            self.assertRegex(line, r"^\S.*\.$")
        return said

    def named(self, sentence, said):
        """The number of the line that a sentence names."""
        found = re.search(rf"line (\d+), page \S+: .*{re.escape(sentence)}", said)
        self.assertTrue(found, f"{sentence!r} is not in {said!r}")
        return int(found[1])

    def test_a_mistake_gets_a_sentence_that_says_where(self):
        for old, new, sentence, near in self.CHANGES:
            with self.subTest(new):
                lines = self.change((old, new))
                said = self.refused()
                self.assertIn(sentence, said)
                if near is not None:
                    self.assertIn(near, lines[self.named(sentence, said) - 1])

    def test_all_mistakes_are_told_at_once(self):
        changes = self.CHANGES[:5]
        self.change(*(change[:2] for change in changes))
        (self.folder / "main.md").write_text("Hello {nobody}, {page:moon}", encoding="utf-8")
        said = self.refused()
        for _, _, sentence, _ in changes:
            self.assertIn(sentence, said)
        self.assertIn("main.md, line 1: nobody knows what {nobody} is", said)
        self.assertIn("{page:moon}", said)

    def test_a_setting_is_found_although_more_is_wrong_below_it(self):
        many = '{ text = "" },\n  { text = "b" },\n  { text = "c" }'
        lines = self.change(('"2 cats"]', '"2", "cats"]'), ('{ text = "Undo" }', many))
        said, page = self.refused(), lines.index("[move]")
        self.assertEqual(self.named("one or two texts", said), page + 3)
        start = lines.index("buttons = [", page) + 1
        self.assertEqual(self.named("room for two buttons", said), start)

    def test_the_same_word_is_found_in_all_its_places(self):
        word = "Donaudampfschifffahrtsgesellschaft"
        text = self.text.replace("1 cat", word).replace("Let it sleep", word)
        places = ("into the status bar", "status"), ("into the button", 'to = "sleep"')
        for indent, (place, near) in itertools.product(("", "  "), places):
            self.path.write_text(re.sub(r"(?m)^(?=[a-z])", indent, text), encoding="utf-8")
            line = self.named(f'"{word}" doesn\'t fit {place}', self.refused())
            self.assertIn(near, text.split("\n")[line - 1])

    def test_a_page_nobody_leads_to(self):
        lines = self.change(('to = "move"', 'to = "sleep"'))
        line = self.named("nothing leads to this page", self.refused())
        self.assertEqual(line, lines.index("[move]") + 1)

    def test_a_picture_must_not_cover_words(self):
        robot, cats = (CAT, 'pictures = ["robot"]'), (CAT, 'pictures = ["cat", "cat"]')
        title = ('title = "Keyboard"', 'title = "My old keyboard"')
        order = ("There is a cat on your keyboard.", "Your order has arrived.")
        beside = (PLACE, f"{PLACE}wide = {{ right = 60, button = 2 }}\n")
        above = (PLACE, f"{PLACE}wide = {{ left = 200, button = 25 }}\n")
        cases = (
            ([robot], []),
            ([robot, order], ['the picture "robot" covers words on big screens.']),
            ([cats], []),
            ([cats, title], ['the picture "cat" covers words on phones.']),
            ([beside], []),
            ([above], ['the picture "cat" covers words on big screens.']),
        )
        for changes, sentences in cases:
            with self.subTest(changes):
                self.change(*changes)
                problems = press_ok.Story(self.path).problems
                self.assertEqual([some.partition("page main: ")[2] for some in problems], sentences)

    def test_missing_and_broken_files(self):
        values = self.folder / "values.json"
        for content in (b"{", b"[1]", b"\xff\xfe\x00"):
            values.write_bytes(content)
            self.assertIn("values.json: ", self.refused("--values", values))
        (self.folder / "move.md").unlink()
        self.assertIn("move.md: this file is missing", self.refused())
        for content in (b"user = ", b"\xff\xfe\x00", b"main = 1"):
            self.path.write_bytes(content)
            self.assertIn("story.toml", self.refused())
        self.path.write_bytes(b"")
        self.assertIn("the first page has to be called [main]", self.refused())
        self.path.unlink()
        self.assertIn("story.toml: this file is missing", self.refused())

    def test_no_wrong_value_ends_in_a_crash(self):
        """Every page stands alone here. Drawing all of them each time would take minutes."""
        data = tomllib.loads(re.sub(r'(to|close) = "\w+"', r'\1 = "main"', EVERY))
        rest = {name: value for name, value in data.items() if not isinstance(value, dict)}
        path, drawn = story_file(self.folder, EVERY), 0
        for name in data.keys() - rest.keys():
            alone = rest | {"main": data[name]}
            for holder, key in list(places_in(alone if name == "two" else data[name])):
                right = holder[key]
                for wrong in (-1, 0, 999, "", "x", [], [[5]], {}, {"x": 1}, [{}]):
                    holder[key] = wrong
                    with mock.patch.object(press_ok.Story, "parse", return_value=alone):
                        story = press_ok.Story(path)
                    self.assertTrue(all(problem.endswith(".") for problem in story.problems))
                    drawn += len(story.windows)
                holder[key] = right
        self.assertGreater(drawn, 100)

    def test_the_readme_can_move_the_cat(self):
        readme = (EXAMPLE.parent / "main.md").read_text(encoding="utf-8")
        block = re.search(r"\[main\.picture\.cat\]\n.*?(?=```)", readme, re.DOTALL)[0]
        lines, shown = block.partition("wide = ")[0], "right = 200, edge = 25"
        for place in (shown, "left = 200, edge = 25", "middle = 150, button = 2"):
            text = self.text.replace(lines, block.replace(shown, place))
            self.assertIn(f"wide = {{ {place} }}", text)
            self.path.write_text(text, encoding="utf-8")
            self.assertEqual(press_ok.Story(self.path).problems, [])


class Files(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        text = "Hi {user}/{repo}, {contact}, {{user}}, {page:main}, { big = 1 } {x:y}</pre><script>"
        story = LOUD.replace("WORD", "a").replace("together", 'contact = "me"\ntogether')
        self.path = story_file(self.folder, story, text)
        self.values = self.folder / "values.json"
        self.values.write_text('{"x:y": 7}', encoding="utf-8")
        self.out = self.folder / "out"

    def run_it(self, *more):
        return press(self.path, self.out, "--values", self.values, *more)

    def test_braces_are_filled_in(self):
        self.assertEqual(self.run_it()[0], 0)
        below = Readme(self.out / "two" / "README.md").below
        first = "Hi someone/someone, me, {user}, https://github.com/someone, { big = 1 } 7"
        self.assertEqual(below, f"{first}</pre><script>")

    def test_a_story_may_come_from_any_editor(self):
        """Notepad puts a mark at the start and ends lines in its own way. A line break in a text is
        a space."""
        self.run_it()
        before, text = files_in(self.out), self.path.read_text(encoding="utf-8")
        self.assertIn("a one two", text)
        broken = text.replace("a one two", "a one\\n  two").replace("\n", "\r\n")
        self.path.write_bytes(b"\xef\xbb\xbf" + broken.encode())
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(files_in(self.out), before)

    def test_phrases_stay_on_one_line(self):
        page = press_ok.tied({"text": "so one two three go"}, ["one two", "one two three"])
        self.assertEqual(page["text"].replace(press_ok.TIE, "_"), "so one_two_three_go")

    def test_files_of_others_stay(self):
        self.run_it()
        history = self.out / "main" / ".history" / "HEAD"
        theirs = self.out / "main" / "window" / "mine.svg"
        old = self.out / "main" / "window" / "77-light.svg"
        history.parent.mkdir()
        for file in (history, theirs):
            file.write_text("mine", encoding="utf-8")
        old.write_text(f"<svg>{press_ok.MARK}</svg>", encoding="utf-8")
        self.assertEqual(self.run_it()[0], 0)
        self.assertEqual(
            [history.read_text(), theirs.read_text(), old.exists()], ["mine", "mine", False]
        )
        readme = self.out / "two" / "README.md"
        readme.write_text("mine", encoding="utf-8")
        before = files_in(self.out)
        answer, said = self.run_it()
        self.assertEqual((answer, files_in(self.out)), (1, before))
        self.assertIn("didn't write this file", said)

    def test_a_folder_that_cannot_be_written_is_named(self):
        with self.assertRaisesRegex(SystemExit, "main.md.*: this can't be written"):
            press(self.path, self.folder / "main.md", "--values", self.values)

    def test_the_last_words_say_where_everything_is(self):
        with contextlib.chdir(self.folder):
            answer, said = press(self.path, "out", "--values", self.values)
        self.assertEqual(answer, 0)
        self.assertIn(f"Open {(self.out / 'look.html').resolve()} and press.", said)

    def test_the_first_page_can_go_elsewhere(self):
        self.assertEqual(self.run_it("--main", self.folder / "repo")[0], 0)
        self.assertTrue((self.folder / "repo" / "README.md").exists())
        self.assertFalse((self.out / "main").exists())

    def test_look_works_in_a_locked_frame_without_a_network(self):
        self.run_it()
        look = (self.out / "look.html").read_text(encoding="utf-8")
        self.assertNotRegex(look, r'(src|srcset|href)="(?!data:|#)')
        self.assertEqual(look.count("<script"), 1)
        self.assertIn("&lt;/pre&gt;&lt;script&gt;", look)
        self.assertRegex(look, r"try \{ history\.pushState\(.*\); \} catch \{\}")
        self.assertEqual(set(re.findall(r'<a href="#(\w+)"', look)), {"main", "two"})
        self.assertEqual(re.findall(r'<article id="page-(\w+)"', look), ["main", "two"])


if __name__ == "__main__":
    unittest.main()
