"""The parts of a window, from the pictures on its upper edge to the status bar at its foot.

A window is a list of rows. Each row says how many dots it needs in a layout, draws itself between
two heights, and has an alt text for people who hear the page. All numbers are dots.
"""

from dots import (
    ALPHABETS,
    FRAME,
    HANGING,
    LAYOUTS,
    PHONE,
    PICTURES,
    SHADOW,
    SMALLER,
    WIDE,
    At,
    alphabet,
    bases,
    between,
    ends,
    outline,
    sentences,
    skyline,
    width,
    wrap,
    wrap_sentences,
)

SIDES = {"left": (0, 1), "middle": (50, 1), "right": (100, -1)}  # percent, and which way to count
TURNS = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def spoken(*parts):
    """Joins the pieces of a window into sentences."""
    return " ".join(part if part[-1] in '.!?"' else part + "." for part in parts if part)


def share(one, other, room):
    """What one gets of the room beside the other: all it needs, unless that is too much for both."""
    return min(one, max(room - other, room // 2))


def title_bar(sheet, left, top, right, bottom, words, until):
    """Navy that dissolves into blue: the further right, the more of 4 x 4 dots have turned."""
    sheet.box("title", left, top, right, bottom)
    reach, lines = sheet.layout.length(left, right) * 11 // 20, []
    for y in range(top, bottom):
        for x, turn in enumerate(TURNS[y % 4]):
            first = reach * (turn + 1) // 18 - reach
            lines.append(((first + (x - first - right.dots) % 4, y), (0, y)))
    sheet.dots("title end", 4, right, lines)
    sheet.write_centred("bold", "white", left + 4, top, bottom, [words], until)


def title_end(layout, words):
    """Where the words in the title bar of a window end, with a little air."""
    return layout.left + (2 * FRAME + 4 + width("bold", words))


def dotted(sheet, left, top, right, bottom):
    """The line inside the button that is already chosen."""
    end = -1 - sheet.layout.length(left, right, sheet.layout.shown[1])
    level = [((-1, top), (end, top)), ((-1, bottom - 1), (end, bottom - 1))]
    sheet.dots("first light", 2, right, [*level, ((-1, top), (-1, bottom))], begin=left)
    sheet.dots("first light", 2, left, [((0, top), (0, bottom))])


# ---------------------------------------------------------------- lines on white


class Words:
    def __init__(self, kind, line, gap, holder=None):
        self.kind, self.text, self.gap = kind, line[kind], gap  # name, big, text or line; air above
        self.then = line.get("then")  # the smaller end of a big line
        self.free = {WIDE: line.get("free", 0)}  # so many dots on the right stay free
        if holder:  # he looks over the edge of the table below
            self.free = {layout: wide + 12 for layout, wide in holder.wide.items()} | {PHONE: 0}
        self.alt = f"{self.text} {self.then}" if self.then else self.text

    def until(self, layout):
        return layout.words_right - self.free.get(layout, 0)

    def lines(self, layout):
        room = layout.length(layout.words_left, self.until(layout))
        if self.kind == "line":  # big, if no sentence has to be broken for it
            big = all(width("big", some) <= room for some in sentences(self.text))
            font = "big" if big else "bold"
            return tuple((font, line) for line in wrap_sentences(font, self.text, room))
        font = {"name": "bold", "text": "regular"}.get(self.kind)
        parts = [(font or alphabet(layout.headline, self.text), self.text)]
        parts += [(layout.strong, self.then)] if self.then else []
        return tuple((font, line) for font, words in parts for line in wrap(font, words, room))

    def height(self, layout):
        return bases(self.lines(layout), layout)[-1]

    def draw(self, sheet, top):
        layout, colour = sheet.layout, self.kind if self.kind in ("name", "big") else "text"
        lines, until = self.lines(layout), self.until(layout)
        sheet.write_all(lines, colour, layout.words_left, top, until)


class Table:
    """A form. Somebody may hold it by its upper edge, and the marked row sticks out on both sides."""

    HEAD, HANDS = 12, 10  # the strip he holds it by, and how many of his rows lie on it

    def __init__(self, line, gap, holder, before):
        self.rows, self.gap = line["table"], gap  # (what, value)
        self.marked = line.get("marked", 0)  # counted from 1
        self.holder, self.before = holder, before  # a Picture, and the words that make room for it
        self.head = self.HEAD if holder else 0
        rows = [f"{what}: {value}" for what, value in self.rows]
        if self.marked:
            rows[self.marked - 1] += " (marked)"
        self.alt = spoken(holder.alt if holder else "", *rows)

    def above(self, layout):
        """Room of its own for the holder. On a phone nothing fits beside him."""
        if not self.holder:
            return 0
        room = self.before.height(layout) + self.gap if self.before and layout is not PHONE else 0
        return max(0, len(self.holder.rows[layout]) - self.HANDS - 6 - room)

    def cells(self, layout):
        """For each row: its height, and (alphabet, base line, words, place, until) for both halves.
        All values stand in one column, so that they can be compared. On a phone they end at the
        same edge, and the marked row gets two lines."""
        fonts = [("regular", "regular")] * len(self.rows)
        if self.marked:
            fonts[self.marked - 1] = (layout.strong, "big")
        cells = [list(zip(pair, row)) for pair, row in zip(fonts, self.rows)]
        what, value = (max(width(*row[side]) for row in cells) for side in (0, 1))
        left, right, end = layout.words_left, layout.words_right, At(100, -SHADOW - 5)
        room = layout.length(left, end)
        column = left + share(what + 4, value, room) + max(0, min(12, room - what - 4 - value))
        for number, ((font, what), (loud, value)) in enumerate(cells, 1):
            marked, place, until = number == self.marked, column, column - 4
            high, base, lower = (38, 24, 24) if marked else (17, 12, 12)
            if layout is PHONE:
                beside = 0 if marked else width(font, what) + 4
                place = right - share(width(loud, value), beside, layout.length(left, right))
                until = right if marked else place - 4
                high, base, lower = (48, 15, 36) if marked else (17, 12, 12)
            stop = end if marked else right
            yield high, [(font, base, what, left, until), (loud, lower, value, place, stop)]

    def height(self, layout):
        rows = sum(high for high, _ in self.cells(layout))
        return self.above(layout) + self.head + rows + (self.marked < len(self.rows))

    def draw(self, sheet, top):
        layout = sheet.layout
        left, right = layout.words_left - 4, layout.words_right + 4
        bottom = top + self.height(layout) - 2 * SHADOW * (self.marked == len(self.rows))
        top += self.above(layout)
        y = top + self.head
        sheet.box("k", left, top, right, bottom)
        if self.holder:
            sheet.box("face", left + 1, top + 1, right - 1, y)
        sheet.box("panel", left + 1, max(y, top + 1), right - 1, bottom - 1)
        if self.holder:
            x = right - (self.holder.wide[layout] + 6)
            self.holder.draw(sheet, x, top + self.HANDS - len(self.holder.rows[layout]))
        for number, (high, cells) in enumerate(self.cells(layout), 1):
            marked = number == self.marked
            if marked:
                end = y + high - SHADOW
                sheet.plate("marked", At(0, 0), y, At(100, -SHADOW), end, shadow=True)
            elif y > top:
                sheet.box("d", left + 1, y, right - 1, y + 1)
            for font, base, words, place, until in cells:
                sheet.write(font, "#" if marked else "text", place, y + base, words, until)
            y += high


# ---------------------------------------------------------------- the rows of a window


class Row:
    alt = ""
    links = None  # or (share of the row in %, the page it leads to, alt) for each slice
    grows = 0  # its share of the room that is left
    loose = False  # the next row begins right where this one ends, also in the middle of a slice
    part = "lines", "into the window"  # its setting in the story, and where a word doesn't fit


class Stage(Row):
    """Pictures on the upper edge of the window, on the right, or where the story puts them."""

    loose = True
    part = "pictures", ""

    def __init__(self, pictures):
        self.pictures = pictures
        self.alt = " ".join(dict.fromkeys(picture.alt for picture in pictures))

    def standing(self, layout):
        """For each picture: itself, its left end, what it stands on, how many rows hang below."""
        x = layout.right - (FRAME + 3 + layout.cross)  # clear of the box with the x
        for picture in reversed(self.pictures):
            if place := picture.settings.get(layout.name):
                side = next(side for side in SIDES if side in place)
                floor = "button" if "button" in place else "edge"
                middle = At(SIDES[side][0], SIDES[side][1] * place[side])
                yield picture, middle - picture.wide[layout] // 2, floor, place[floor]
            else:
                x -= picture.wide[layout] + 6
                yield picture, x, "edge", HANGING[picture.drawing(layout)]

    def need(self, layout):
        standing = self.standing(layout)
        return max([0, *(len(p.rows[layout]) - low for p, _, on, low in standing if on == "edge")])

    def draw(self, sheet, top, height):
        for picture, x, floor, low in self.standing(sheet.layout):
            rows = picture.rows[sheet.layout]
            y = sheet.floors[floor] + low - len(rows)
            if sheet.covers_words(rows, x, y):
                sheet.misfits.append((picture.name, f'the picture "{picture.name}" covers words'))
            picture.draw(sheet, x, y)


class Title(Row):
    loose = True
    part = "title", "into the title bar"

    def __init__(self, text, close, share):
        self.text, self.close = text, close  # close is the page the x leads to, or nothing
        self.alt = f"A window called {text}."
        if close:
            self.links = [(100 - share, None, self.alt), (share, close, "Close the window")]

    def need(self, layout):
        return round(36 / layout.dot)

    def draw(self, sheet, top, height):
        layout, size = sheet.layout, sheet.layout.cross
        right, top, bottom = layout.right - FRAME, top + FRAME, top + height - 1
        x, y = right - (3 + size), (top + bottom - size) // 2
        until = (x if self.close else right) - FRAME
        title_bar(sheet, layout.left + FRAME, top, right, bottom, self.text, until)
        if self.close:
            sheet.plate("button", x, y, x + size, y + size)
            cross = PICTURES["large-cross" if layout is PHONE else "cross"]
            x, y = x + (size - len(cross[0])) // 2, y + (size - len(cross)) // 2
            sheet.add("button words", outline(cross, "#"), x, y)


class Field(Row):
    """The one thing a window says, on a coloured field, and a picture in its lower right corner.
    The words and the picture are moved together until they would touch."""

    grows = 2
    AIR, APART = 9, 4  # above and below the words; between them and the picture

    def __init__(self, line, picture):
        self.text, self.picture = line.get("alarm") or line["big"], picture
        self.colour, self.ink = line.get("field", "red"), "white"
        if self.colour == "grey":
            self.colour, self.ink = "face", "alarm" if "alarm" in line else "big"
        self.huge = line.get("huge", False)  # it sticks out, on big screens in huge letters
        self.alt = spoken(self.text, picture.alt if picture else "")
        self.arranged = {layout: self.arrange(layout) for layout in LAYOUTS}

    def edges(self, layout):
        """Left and right end of the coloured field, without its black line."""
        if self.huge:
            return At(0, 1), At(100, -SHADOW - 1)
        return layout.left + (FRAME + 1), layout.right - (FRAME + 1)

    def touch(self, layout, lines, top, picture_top):
        """Would the words, if they begin at top, come too close to the picture at picture_top?"""
        if not self.picture:
            return False
        right = self.edges(layout)[1] - (self.picture.wide[layout] + self.APART)
        before = layout.length(layout.words_left, right, min(layout.usual))
        begins = [before + len(row) - len(row.lstrip(".")) for row in self.picture.rows[layout]]
        for (font, line), base in zip(lines, bases(lines, layout)):
            first = top + base - ALPHABETS[font].above - picture_top
            for y, end in enumerate(ends(font, line), first):
                near = begins[max(0, y - self.APART) : max(0, y + self.APART + 1)]
                if end and near and min(near) < end:
                    return True
        return False

    def ways(self, layout, font, room):
        """Every way to break the words: (dots needed, lines, first row for the picture)."""
        longest = max(width(font, tied) for tied in self.text.split(" "))
        rooms = range(room, min(longest, room) - 1, -1)
        for lines in dict.fromkeys(tuple(wrap(font, self.text, narrow)) for narrow in rooms):
            lines, top, enough = tuple((font, line) for line in lines), 3, 0
            if self.picture:
                rows = self.picture.settings.get("rows", {})
                enough = rows.get(layout.name, len(self.picture.rows[layout]))
            while self.touch(layout, lines, self.AIR, top):
                top += 1
            yield max(2 * self.AIR + bases(lines, layout)[-1], top + enough), lines, top

    def arrange(self, layout):
        """The way with the fewest dots; one line more has to save ten. It is written in the loudest
        alphabet that needs no more than three lines and leaves room for the picture beside them.
        On a phone nothing fits beside a picture, so the words stand above it."""
        room = layout.length(layout.words_left, layout.words_right)
        fonts = ["huge"] * (self.huge and layout is WIDE) + ["poster", "big"]
        for font in fonts[-1:] if self.picture and layout is PHONE else fonts:
            if alphabet(font, self.text) == font:
                ways = self.ways(layout, font, room)
                need, lines, top = min(ways, key=lambda way: way[0] + 10 * len(way[1]))
                fits = len(lines) <= 3 and max(width(*line) for line in lines) <= room
                beside = not self.picture or need <= len(self.picture.rows[layout]) + self.AIR
                if fits and beside or font == "big":
                    return need, lines, top

    def need(self, layout):
        return self.arranged[layout][0] + (2 + SHADOW if self.huge else 0)

    def draw(self, sheet, top, height):
        layout, (left, right) = sheet.layout, self.edges(sheet.layout)
        _, lines, low = self.arranged[layout]
        if self.huge:
            bottom = top + height - SHADOW
            sheet.shadow(left - 1, top, right + 1, bottom)
            sheet.box("#", left - 1, top, right + 1, bottom)
            top, height = top + 1, bottom - top - 2
        else:  # a line for the picture to stand on, or white paper would run into the white panel
            height -= 1
            sheet.box("#", left, top + height, right, top + height + 1)
        sheet.box(self.colour, left, top, right, top + height)
        if self.picture:
            low = max(low, height - len(self.picture.rows[layout]))
            self.picture.draw(sheet, right - self.picture.wide[layout], top + low, height - low)
        middle = first = (height - bases(lines, layout)[-1]) // 2
        while first > self.AIR and self.touch(layout, lines, first, low):
            first -= 1
        top += (first + self.AIR) // 2 if first < middle else first
        sheet.write_all(lines, self.ink, layout.words_left, top, layout.words_right)


class Body(Row):
    """The lines that stand on white: Words and Tables."""

    grows = 2

    def __init__(self, lines, below):
        self.lines, self.below = lines, below  # below: air under the last one
        self.alt = spoken(*(line.alt for line in lines))

    def need(self, layout):
        return sum(line.gap + line.height(layout) for line in self.lines) + self.below

    def draw(self, sheet, top, height):
        """Spare room goes into the gaps, each getting its share."""
        spare, passed = height - self.need(sheet.layout), 0
        gaps = sum(line.gap for line in self.lines) + self.below
        for line in self.lines:
            passed += line.gap
            line.draw(sheet, top + line.gap + spare * passed // gaps)
            top += line.gap + line.height(sheet.layout)


class Giant(Row):
    """One button across the whole column, wider than its window."""

    part = "buttons", "into the button"

    def __init__(self, button):
        self.text = button["giant"]
        self.links = [(100, button["to"], self.text)]

    def need(self, layout):
        return round(144 / layout.dot)

    def draw(self, sheet, top, height):
        layout, words, arrow = sheet.layout, self.text, PICTURES["arrow"]
        left, right = At(0, 0), At(100, -SHADOW)
        top, bottom = top + layout.lift, top + height - SHADOW
        sheet.plate("first", left, top, right, bottom, deep=2, shadow=True)
        dotted(sheet, left + 6, top + 6, right - 6, bottom - 6)
        room = layout.length(left, right) - 2 * (len(arrow[0]) + 14)
        font = alphabet("giant", words)
        while font in SMALLER and width(font, words) > room:
            font = alphabet(SMALLER[font], words)
        wide = width(font, words)
        place = between(left, right) - wide // 2
        for colour, x, down in (("first shade", 3, 6), ("white", 0, 0)):
            sheet.write_centred(font, colour, place + x, top, bottom + down, [words], right - 14)
        y = min((top + bottom) // 2 + 2, bottom - 9 - len(arrow))
        sheet.picture(arrow, place + (wide + 4), y)


class Buttons(Row):
    """Two buttons side by side, one across the panel, or a small one on the right."""

    part = "buttons", "into the button"

    def __init__(self, buttons, small=False):
        self.buttons, self.small = buttons, small
        shares = [100]
        if len(buttons) == 2:  # one that is greyed out is smaller
            one, other = ("to" in button for button in buttons)
            shares = [50, 50] if one == other else [68.75, 31.25] if one else [31.25, 68.75]
        self.cut = shares[0]
        grey = ["" if "to" in button else " (greyed out)" for button in buttons]
        links = [(button.get("to"), button["text"] + end) for button, end in zip(buttons, grey)]
        self.links = [(share, *link) for share, link in zip(shares, links)]
        if small:
            self.links = [(56.25, None, ""), (43.75, *links[0])]

    def placed(self, layout):
        """For each button: itself, its alphabet, its left and right edge, its lines of text."""
        left, right = layout.words_left, layout.words_right
        off = SHADOW // 2 if self.cut == 50 else 0  # the window ends before the column does
        for n, button in enumerate(self.buttons):
            font = layout.strong if "to" in button and not self.small else "bold"
            if self.small:
                wide = width(font, button["text"]) + layout.small[1]
                left = right - min(wide, layout.length(At(50, 0), right))
            a = At(self.cut, 3 - off) if n else left
            b = right if n == len(self.buttons) - 1 else At(self.cut, -3 - off)
            yield button, font, a, b, wrap_sentences(font, button["text"], layout.length(a, b) - 12)

    def need(self, layout):
        lines = max(len(lines) for *_, lines in self.placed(layout))
        leading = ALPHABETS[layout.strong].leading[layout.number]
        return (layout.small[0] if self.small else layout.button) + leading * (lines - 1)

    def draw(self, sheet, top, height):
        for button in self.placed(sheet.layout):
            self.draw_one(sheet, top + 2, top + height - 8, *button)

    def draw_one(self, sheet, top, bottom, button, font, left, right, lines):
        """The one that is already chosen has a thicker line, not a larger box."""
        first, off = button.get("first"), "to" not in button
        face, rim = ("face", 0) if off else ("first", 2) if first else ("button", 1)
        sheet.plate(face, left, top, right, bottom, rim)
        if first:
            dotted(sheet, left + 4, top + 4, right - 4, bottom - 4)
        colour = "off words" if off else "white" if first else "button words"
        leading = ALPHABETS[font].leading[sheet.layout.number]
        base = (top + bottom + ALPHABETS[font].capital - leading * (len(lines) - 1)) // 2
        if any(column and column[1] >= 0 for column in skyline(font, lines[-1])):
            base -= 1  # letters that hang below the line need room too
        for n, line in enumerate(lines):
            place, y = between(left, right) - width(font, line) // 2, base + n * leading
            if off:
                sheet.write(font, "off edge", place + 1, y + 1, line, right, button["text"])
            sheet.write(font, colour, place, y, line, right - 2, button["text"])


class Status(Row):
    """The bar at the foot of the window. It is as low as its words allow, and the window ends with
    it. Where another layout needs a higher slice, the rest of the slice stays empty."""

    loose = True
    part = "status", "into the status bar"

    def __init__(self, cells):
        self.alt = spoken(*cells)
        self.cells = {layout: self.split(layout, *cells) for layout in LAYOUTS}

    @staticmethod
    def split(layout, one, other=None):
        """(left, right, lines) of each cell. The first one is as wide as its words on one line or
        on two, whatever makes the bar lower."""
        left, right = layout.left + FRAME, layout.right - FRAME
        if not other:
            return [(left, right, wrap("regular", one, layout.length(left, right) - 11))]
        ways, long = [], width("regular", one)
        least = max(width("regular", word) for word in other.split(" ")) + 12
        for room in (long, *range(long // 2, long)):
            first = wrap("regular", one, room)
            wide = max(width("regular", line) for line in first) + 11
            middle = left + share(wide, least, layout.length(left, right))
            room = layout.length(middle, right) - 11
            second = wrap("regular", other, room)
            too_long = max(width("regular", line) for line in second) > room
            cells = [(left, middle, first), (middle + 1, right, second)]
            ways.append((too_long, max(len(first), len(second)), len(first), cells))
        return min(ways, key=lambda way: way[:3])[3]

    def need(self, layout):
        return 12 + 12 * max(len(lines) for *_, lines in self.cells[layout])

    def draw(self, sheet, top, height):
        top, bottom = top + 1, top + height - SHADOW - FRAME
        for left, right, lines in self.cells[sheet.layout]:
            sheet.plate("face", left, top, right, bottom, rim=0, sunken=True)
            place, until = left + 5, right - 5
            sheet.write_centred("regular", "text", place, top, bottom, lines, until)
