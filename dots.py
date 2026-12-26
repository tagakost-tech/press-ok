"""Dots: the letters and pictures made of them, the three layouts, and the sheet to draw on.

Down, dots are counted from the top of the window. Across, a place is At(percent, dots): so many dots
to the right of so many percent of the column. At(0, 10) hangs from the left edge, At(100, -4) from
the right one. That way a window grows with its column, and its dots stay as large as they are.
"""

import itertools
import math
import re
from functools import cache
from pathlib import Path
from typing import NamedTuple

# fmt: off
COLOURS = {  # name: (by day, by night)
    # what the signs in pictures.txt mean
    "#": ("#000000", "#04060c"), "k": ("#000000", "#a3adc2"), "w": ("#ffffff", "#e6ebf7"),
    "g": ("#c8c8c8", "#a3adc2"), "d": ("#808080", "#6d7790"), "b": ("#000080", "#2338b8"),
    "u": ("#1068b0", "#2f86d6"), "i": ("#a8dcf4", "#ffd84a"), "t": ("#009090", "#0f8f90"),
    "l": ("#80d8d0", "#7fdcd2"), "e": ("#005860", "#07545c"), "r": ("#d01010", "#e23b3b"),
    "p": ("#ff9696", "#ffb4ac"), "m": ("#800000", "#8f1d1d"), "y": ("#ffd040", "#ffd84a"),
    "o": ("#b87810", "#bb8422"), "G": ("#20a040", "#35b45a"), "v": ("#006028", "#0f6a35"),
    # the window
    "face": ("#e6e6e6", "#3a435a"), "panel": ("#ffffff", "#10162c"),
    "light": ("#ffffff", "#77829c"), "shade": ("#808080", "#1b2133"),
    "shadow": ("#00000099", "#3450b8"), "white": ("#ffffff", "#ffffff"),
    "title": ("#000080", "#1a2a9e"), "title end": ("#1068b0", "#1a6cb8"),
    "red": ("#c00000", "#bc1717"), "teal": ("#00707a", "#0b5f68"),
    "marked": ("#ffd84a", "#ffcf3a"), "marked light": ("#ffffff", "#e6ebf7"),
    "marked shade": ("#b87810", "#a86c0c"),
    # the words
    "name": ("#800000", "#ff9d8c"), "big": ("#000080", "#b6cdff"),
    "text": ("#000000", "#e8ecf6"), "alarm": ("#c00000", "#ff9d8c"),
    # the buttons
    "first": ("#000080", "#2a4fd4"), "first light": ("#6c7cd8", "#86a2ff"),
    "first shade": ("#000038", "#142a86"), "button": ("#c0c0c0", "#56617c"),
    "button words": ("#000000", "#ffffff"), "off words": ("#5c5c5c", "#b9c2d2"),
    "off edge": ("#ffffff", "#1b2133"),
}
# fmt: on


class Alphabet(NamedTuple):
    """How the letters of one alphabet in letters.txt stand. All numbers are dots."""

    above: int  # rows above the line that the letters stand on
    capital: int  # the height of a capital
    leading: tuple  # from one line of text to the next, in each layout
    air: int = 2  # empty rows between two lines of text, at least
    tail: int = 0  # how far the tail of a j reaches back, or the gap before it looks too wide


ALPHABETS = {
    "regular": Alphabet(9, 8, (13, 13, 12), air=1),
    "bold": Alphabet(9, 8, (14, 13, 12)),
    "big": Alphabet(15, 14, (20, 20, 17), tail=2),
    "poster": Alphabet(22, 21, (28, 28, 26), tail=4),
    "huge": Alphabet(36, 34, (43, 43, 43), air=3, tail=7),
    "giant": Alphabet(46, 46, (55, 55, 55)),
}
SMALLER = {"giant": "huge", "huge": "poster", "poster": "big"}  # these lack some letters
TIE = "\u00a0"  # a space that breaks only if there is no other way


def read_dots(name, signs):
    """Reads letters.txt or pictures.txt into {part: {letter or picture: (row, row, ...)}}."""
    text = (Path(__file__).resolve().parent / name).read_text(encoding="utf-8")
    parts, part, block = {"": {}}, "", []
    for number, line in enumerate([*text.split("\n"), ""], 1):
        line = line.strip()
        if line.startswith("--"):
            continue
        if line and not line.startswith("=="):
            block.append((number, line))
            continue
        parts[part] |= read_block(name, block, signs) if block else {}
        block = []
        if line:
            part = line.strip("= ")
            parts[part] = {}
    return parts


def read_block(file, block, signs):
    """What is drawn in some lines, (number, line), side by side and below a line with the names."""
    (heading, names), *lines = block
    names, drawn = names.split(), {}
    rows = [(number, line.split(None, len(names) - 1)) for number, line in lines]
    for i, name in enumerate(names):
        column = [(number, row[i] if i < len(row) else "") for number, row in rows]
        sizes = [len(row) for _, row in column]
        usual = max(sizes, key=sizes.count, default=0)
        if not usual:
            raise SystemExit(f'{file}, line {heading}: nothing is drawn below "{name}".')
        for number, row in column:
            if len(row) != usual:
                here = f'{file}, line {number}: this row of "{name}" has {len(row)} dots'
                raise SystemExit(f"{here}, the others have {usual}.")
            if strange := set(row) - signs:
                raise SystemExit(f'{file}, line {number}: "{min(strange)}" is no colour.')
        drawn[name] = tuple(row for _, row in column)
    return drawn


LETTERS = read_dots("letters.txt", {"#", "."})
for letters in LETTERS.values():
    if "space" in letters:
        letters[" "] = letters[TIE] = letters.pop("space")
SIGNS = {".", *(name for name in COLOURS if len(name) == 1)}
PICTURES, HANGING = {}, {}  # {name: its rows}, {name: how many of them hang below the edge}
for heading, rows in read_dots("pictures.txt", SIGNS)[""].items():
    name, _, hanging = heading.partition(":")
    PICTURES[name], HANGING[name] = rows, int(hanging or 0)


class At(NamedTuple):
    """A place across: so many dots to the right of so many percent of the column."""

    percent: float
    dots: int

    def __add__(self, dots):
        return At(self.percent, self.dots + dots)

    def __sub__(self, dots):
        return At(self.percent, self.dots - dots)


def between(left, right):
    return At((left.percent + right.percent) / 2, (left.dots + right.dots) // 2)


FRAME, SHADOW = 3, 4  # dots


SETTINGS = {  # one column for each kind of screen, in dots if nothing else is said
    "name": ("wide", "medium", "phone"),
    "screens": ("big screens", "small laptops", "phones"),
    "dot": (2, 2, 1.5),  # px
    "shown": ((800, 1100), (560, 816), (276, 576)),  # the narrowest and the widest column, px
    "usual": (  # the column widths that such screens really have, px
        (846, 838, 831, 829, 823, 821),
        (590, 582),
        (278, 293, 309, 326, 383),
    ),
    "out": (10, 6, 4),  # how far things that must be seen stick out of the window
    "pad": (12, 9, 6),  # air between the edge of the white panel and the words
    "headline": ("poster", "big", "big"),  # the alphabet of a big line
    "strong": ("big", "bold", "bold"),  # the alphabet of buttons and marked things
    "cross": (11, 10, 14),  # the box with the x
    "lift": (0, 2, 8),  # air above a giant button
    "button": (40, 34, 38),  # the height of a button
    "small": ((22, 40), (34, 34), (38, 26)),  # a small one: height, air beside its words
    "message": ((204, 208), (140, 200), (173, 173)),  # its width beside another one, and alone
    "aside": ((10, 8), (10, 8), (5, 5)),  # in a message: air left and right of the picture
    "cover": ((17, 1), (17, 1), (2, 2)),  # of the title bar: beside its words, and above them
}


class Layout:
    """The same window for one kind of screen: one column of the table above."""

    def __init__(self, number):
        self.number = number
        for name, values in SETTINGS.items():
            setattr(self, name, values[number])
        self.left, self.right = At(0, self.out), At(100, -SHADOW - self.out)
        self.words_left = self.left + (FRAME + 1 + self.pad)
        self.words_right = self.right - (FRAME + 1 + self.pad)

    def length(self, left, right, column=None):
        """How many dots lie between two places, in the narrowest column if none is given (px)."""
        share = (right.percent - left.percent) / 100
        return math.floor(share * (column or self.shown[0]) / self.dot) + right.dots - left.dots


LAYOUTS = WIDE, MEDIUM, PHONE = [Layout(number) for number in range(3)]


# ---------------------------------------------------------------- lines of text


def alphabet(font, words):
    """The alphabet of this name, or the next smaller one that has all the letters."""
    while font in SMALLER and not LETTERS[font].keys() >= set(words):
        font = SMALLER[font]
    return font


def spread(font, words):
    """The letters of a line of text, each with the place where it begins, in dots from the left."""
    x, before = 0, ()
    for letter in words:
        rows = LETTERS[font][letter]
        if letter == "j" and x:
            x -= ALPHABETS[font].tail
        ends = [y for y, row in enumerate(before) if row[-1] == "#"]
        if any(row[0] == "#" for y in ends for row in rows[max(0, y - 1) : y + 2]):
            x += 2  # or these two would grow together, like the Y and the E of YES
        yield x, rows
        x, before = x + len(rows[0]), rows


@cache
def ends(font, words):
    """For each row of a line of text: how far its last dot is from the left, 0 if it is empty."""
    far = {}
    for x, rows in spread(font, words):
        for y, row in enumerate(rows):
            far[y] = x + len(row.rstrip(".")) if "#" in row else far.get(y, 0)
    return list(far.values())


def width(font, words):
    return max(ends(font, words))


def wrap(font, words, room):
    """Breaks words into lines. A word that is too long gets a line of its own and sticks out."""
    lines = []
    for tied in words.split(" "):
        for word in [tied] if width(font, tied) <= room else tied.split(TIE):
            if lines and width(font, f"{lines[-1]} {word}") <= room:
                lines[-1] += f" {word}"
            else:
                lines.append(word)
    return lines


def sentences(words):
    return re.split(rf"(?<=[.!?])[ {TIE}]", words)


def wrap_sentences(font, words, room):
    """For short loud sentences: one shares a line with the one before only if all of it fits."""
    lines = []
    for sentence in sentences(words):
        if lines and width(font, f"{lines[-1]} {sentence}") <= room:
            lines[-1] += f" {sentence}"
        else:
            lines += wrap(font, sentence, room)
    return lines


@cache
def skyline(font, words):
    """For each column of a line of text: its highest and lowest dot, down from the base line."""
    columns = {}
    for x, rows in spread(font, words):
        for y, row in enumerate(rows, -ALPHABETS[font].above):
            for i, dot in enumerate(row, x):
                if dot == "#":
                    high, low = columns.get(i, (y, y))
                    columns[i] = min(high, y), max(low, y)
    return [columns.get(i) for i in range(max(columns) + 1)]


@cache
def bases(lines, layout):
    """The row on which each line of text stands, down from the top of the first capital. lines is
    ((alphabet, words), ...). Where dots of two lines would come too close, the distance grows, for
    all lines of that alphabet. The last base is also the height of the text."""
    pairs = {}
    for (upper, above), (lower, below) in itertools.pairwise(lines):
        kind, tops = ALPHABETS[lower], skyline(lower, below)
        least = [kind.leading[layout.number] + (0 if upper == lower else 2)]
        for x, column in enumerate(skyline(upper, above)):
            near = tops[max(0, x - kind.air) : x + kind.air + 1] if column else []
            least += [column[1] - top[0] + kind.air + 1 for top in near if top]
        pairs[upper, lower] = max(pairs.get((upper, lower), 0), *least)
    steps = [pairs[upper, lower] for (upper, _), (lower, _) in itertools.pairwise(lines)]
    return list(itertools.accumulate(steps, initial=ALPHABETS[lines[0][0]].capital))


# ---------------------------------------------------------------- shapes


@cache
def outline(rows, signs):
    """Walks around all dots that carry one of these signs. Returns closed loops of corners; those
    around holes run in the other direction."""
    dots = {(x, y) for y, row in enumerate(rows) for x, dot in enumerate(row) if dot in signs}
    edges = {}
    for x, y in sorted(dots):
        for here, there, beside in (
            ((x, y), (x + 1, y), (x, y - 1)),
            ((x + 1, y), (x + 1, y + 1), (x + 1, y)),
            ((x + 1, y + 1), (x, y + 1), (x, y + 1)),
            ((x, y + 1), (x, y), (x - 1, y)),
        ):
            if beside not in dots:
                edges.setdefault(here, []).append(there)
    loops = []
    while edges:
        start = point = min(edges)
        loop, level = [], None
        while not loop or point != start:
            there = edges[point].pop()
            if not edges[point]:
                del edges[point]
            if (there[1] == point[1]) != level:
                loop.append(point)
                level = there[1] == point[1]
            point = there
        loops.append(loop)
    return loops


class Shape(NamedTuple):
    """Something in one colour that hangs from one place across."""

    percent: float
    colour: str
    kind: str  # "box", "letters", "picture" or "dots"
    parts: list  # closed loops of corners; for dots the straight lines (from, to) they lie on
    every: int = 1  # dots only: the first one, then every so many
    begin: At | None = None  # dots only: they are cut off left of this place


class Sheet:
    """A pile of shapes for one layout. Later ones cover earlier ones."""

    def __init__(self, layout, misfits, place=""):
        self.layout = layout
        self.misfits = misfits  # collects what doesn't fit: (its text or picture, what is wrong)
        self.place = place  # where the words of such a sentence don't fit, "into the button"
        self.end = math.inf  # the row at which the page ends
        self.pile = []
        self.arrivals = []  # (sheet, empty frames): the messages that come later
        self.floors = {}  # {name: row}: what pictures can stand on
        self.steady = {}  # {percent: px}: how far its pictures are moved, see Window.steady

    def add(self, colour, loops, place, y=0, kind="box"):
        moved = [[(a + place.dots, b + y) for a, b in loop] for loop in loops]
        self.pile.append(Shape(place.percent, colour, kind, moved))

    def box(self, colour, left, top, right, bottom):
        """A box between two places. If they hang from different edges, it is made of pieces as wide
        as the narrowest column allows, so many that they still overlap in the widest one."""
        short, long = (self.layout.length(left, right, column) for column in self.layout.shown)
        more = math.ceil((long - short) / max(1, short - 4))
        for n in range(more + 1):
            part = n / max(1, more)
            place = At(
                left.percent + part * (right.percent - left.percent),
                left.dots + round(part * (right.dots - left.dots - short)),
            )
            a, b = (0, short) if part in (0, 1) else (1, short - 1)
            self.add(colour, [[(a, top), (b, top), (b, bottom), (a, bottom)]], place)

    def plate(self, face, left, top, right, bottom, rim=1, deep=1, shadow=False, sunken=False):
        """A plate with a black rim, light from the top left and dark at the bottom right."""
        if shadow:
            self.shadow(left, top, right, bottom)
        if rim:
            self.box("#", left, top, right, bottom)
        own = [f"{face} light", f"{face} shade"]
        light, shade = own if own[0] in COLOURS else ("light", "shade")
        left, top, right, bottom = left + rim, top + rim, right - rim, bottom - rim
        self.box(light if sunken else shade, left, top, right, bottom)
        self.box(shade if sunken else light, left, top, right - deep, bottom - deep)
        self.box(face, left + deep, top + deep, right - deep, bottom - deep)

    def dots(self, colour, every, place, lines, begin=None):
        """Single dots along lines that run from right to left, as long as in the widest column. In
        others they are cut off at begin, if that hangs from another edge."""
        cut = begin if begin and begin.percent != place.percent else None
        moved = [((a + place.dots, b), (c + place.dots, d)) for (a, b), (c, d) in lines]
        self.pile.append(Shape(place.percent, colour, "dots", moved, every, cut))

    def shadow(self, left, top, right, bottom):
        """Every other dot, so what lies under it still shows. All shadows use the same chequered
        pattern from the right edge on, so where two of them cross, none fills the other's holes."""
        x, end = right.dots, SHADOW - self.layout.length(left, right, self.layout.shown[1])
        top += SHADOW
        lines = [((n, top + (x + n + top) % 2), (n, bottom + SHADOW)) for n in range(SHADOW)]
        self.dots("shadow", 2, right, lines)
        lines = [((-1 - (x + 1 + y) % 2, y), (end, y)) for y in range(bottom, bottom + SHADOW)]
        self.dots("shadow", 2, right, lines, begin=left + SHADOW)

    def write(self, font, colour, place, base, words, until, text=""):
        """Writes one line, which may be a part of a longer text. It stands on the row base and has
        to end before until."""
        if self.layout.length(place, until) < width(font, words):
            self.misfits.append((text or words, f'"{words}" doesn\'t fit {self.place}'))
        letters = [(x, outline(rows, "#")) for x, rows in spread(font, words)]
        loops = [[(a + x, b) for a, b in loop] for x, loops in letters for loop in loops]
        self.add(colour, loops, place, base - ALPHABETS[font].above, "letters")

    def write_all(self, lines, colour, place, top, until):
        """Writes lines of text, ((alphabet, words), ...), one below the other."""
        for (font, words), base in zip(lines, bases(lines, self.layout)):
            text = " ".join(some for its_font, some in lines if its_font == font)
            self.write(font, colour, place, top + base, words, until, text)

    def write_centred(self, font, colour, place, top, bottom, lines, until, leading=12):
        """Writes lines of text in the middle between two rows."""
        base = (top + bottom + ALPHABETS[font].capital - leading * (len(lines) - 1)) // 2
        for n, words in enumerate(lines):
            self.write(font, colour, place, base + leading * n, words, until, " ".join(lines))

    def covers_words(self, rows, place, y):
        """Would a drawing lie on words that are already there, in a column of any width?"""
        for shape in (shape for shape in self.pile if shape.kind == "letters"):
            words = At(shape.percent, 0)
            moves = [self.layout.length(place, words, column) for column in self.layout.shown]
            for loop in shape.parts:
                xs, ys = zip(*loop)
                left, right = max(0, min(moves) + min(xs)), max(0, max(moves) + max(xs))
                beside = rows[max(0, min(ys) - y) : max(0, max(ys) - y)]
                if any(row[left:right].strip(".") for row in beside):
                    return True
        return False

    def picture(self, rows, place, y):
        """Puts a drawing down. Its black also lies under its colours, so nothing shines through."""
        signs = sorted({dot for row in rows for dot in row} - {"."})
        self.add("#", outline(rows, "".join(signs)), place, y, "picture")
        for sign in signs:
            if sign != "#":
                self.add(sign, outline(rows, sign), place, y, "picture")


class Picture:
    """One drawing with its settings, which stand under [PAGE.picture.NAME]."""

    def __init__(self, name, settings):
        self.name, self.settings = name, settings.get(name, {})
        self.alt = self.settings.get("alt", f"Picture: {name}.")
        self.rows = {layout: PICTURES[self.drawing(layout)] for layout in LAYOUTS}
        self.wide = {layout: len(rows[0]) for layout, rows in self.rows.items()}

    def drawing(self, layout):
        """Big screens use the drawing NAME-large, if there is one."""
        name = self.settings.get(layout.name, {}).get("drawing", self.name)
        return f"{name}-large" if layout is WIDE and f"{name}-large" in PICTURES else name

    def draw(self, sheet, place, y, tall=None):
        layout, rows = sheet.layout, self.rows[sheet.layout][:tall]
        end = place + self.wide[layout]
        sides = layout.length(At(0, 0), place), layout.length(end, At(100, 0))
        if min(*sides, y, sheet.end - y - len(rows)) < 0:
            sheet.misfits.append((self.name, f'the picture "{self.name}" sticks out of the page'))
        sheet.picture(rows, place, y)
