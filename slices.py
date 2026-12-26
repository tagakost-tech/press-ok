"""From a page of the story to slices: SVG files that GitHub shows side by side and below each other.

A README can't hold scripts or styles, so a window is a stack of pictures, and each of them can be a
link. A slice has a fixed height, but no width and no viewBox: GitHub then shows it as wide as the
column allows without scaling it. One dot stays one dot, and the slice picks its layout by the width
at which it is shown.
"""

import itertools
import math
from functools import cache
from typing import NamedTuple

from dots import COLOURS, FRAME, LAYOUTS, MEDIUM, PHONE, SHADOW, WIDE, At, Picture, Sheet, wrap
from window import (
    Body,
    Buttons,
    Field,
    Giant,
    Row,
    Stage,
    Status,
    Table,
    Title,
    Words,
    spoken,
    title_bar,
    title_end,
)

MARK = "<!--Made by press-ok-->"  # at the start of every file this program writes
STEP = 12  # px. The height of a slice is so many times this: whole dots in all layouts, also zoomed
GAPS = {"name": 9, "big": 9, "text": 12, "line": 12, "table": 13}  # air above each kind of line
FIRST, NEXT = 400, 900  # ms until the first message is there, and then from one to the next


class Messages(Row):
    """Small windows that arrive one after the other on top of the big one."""

    grows = 1
    part = "messages", "into the message"
    BAR = 16  # from the top edge of a message to its grey field

    def __init__(self, messages, title):
        self.messages = messages  # (from, text, picture)
        self.title = title  # the words in the title bar, or nothing if they must not touch the bar
        self.alt = " ".join(spoken(f"{who}: {text}") for who, text, _ in messages)

    def aside(self, layout, picture):
        """From the left edge of a message to its words."""
        left, right = layout.aside
        return left + max(22, picture.wide[layout]) + right if picture else left

    def places(self, layout):
        """For each message: left, top, right, bottom, its lines. Two stand side by side and the
        next in front of them; on a phone each stands below the last, further to the right."""
        together, floor = 1 if layout is PHONE else 2, 0
        for n in range(0, len(self.messages), together):
            some, bottoms = self.messages[n : n + together], []
            wide = layout.message[len(some) == 1]
            for right, (_, words, picture) in enumerate(some):
                left = At(100, -SHADOW - wide) if right else At(0, 0)
                if layout is PHONE:
                    part = n / max(1, len(self.messages) - 1)
                    room = 2 * layout.out + SHADOW + wide
                    left = At(100 * part, round(layout.out - room * part))
                elif len(some) == 1:
                    left = At(50, -wide // 2)
                lines = wrap("regular", words, wide - self.aside(layout, picture) - 8)
                high = len(picture.rows[layout]) if picture else 0
                tall = max(30, 10 + 12 * len(lines), high + 4)
                top = floor + 6 * right  # the right one stands lower
                bottoms.append(top + self.BAR + tall)
                yield left, top, left + wide, bottoms[-1], lines
            floor = max(bottoms) - 4  # the next one covers a little of these

    def need(self, layout):
        """They lie on the title bar, as deep as they can without cutting its words."""
        places = [(left, bottom) for left, _, _, bottom, _ in self.places(layout)]
        if not self.title:
            return max(bottom for _, bottom in places) + 2 * SHADOW
        end, (off, on) = title_end(layout, self.title), layout.cover
        return max(
            bottom - (off if layout.length(end, left) >= 0 else on) for left, bottom in places
        )

    def draw(self, sheet, top, height):
        spare = height - self.need(sheet.layout)
        for n, (left, y, right, bottom, lines) in enumerate(self.places(sheet.layout)):
            down = top + spare * (n + 1) // len(self.messages)
            edges = left, y + down, right, bottom + down
            message = Sheet(sheet.layout, sheet.misfits, sheet.place)
            self.draw_one(message, *self.messages[n], lines, *edges)
            frames = [self.empty_frame(sheet.layout, part, *edges) for part in (0.35, 0.7)]
            sheet.arrivals.append((message, frames))

    def draw_one(self, sheet, who, _, picture, lines, left, top, right, bottom):
        layout, field, until = sheet.layout, top + self.BAR, right - 2 * FRAME
        sheet.plate("#", left, top, right, bottom, rim=0, shadow=True)
        sheet.plate("face", left, top, right, bottom)
        title_bar(sheet, left + FRAME, top + FRAME, right - FRAME, field, who, until)
        bottom -= 2
        if picture:
            x = left + layout.aside[0] + max(0, 22 - picture.wide[layout]) // 2
            picture.draw(sheet, x, (field + bottom) // 2 - len(picture.rows[layout]) // 2)
        left += self.aside(layout, picture)
        sheet.write_centred("regular", "text", left, field, bottom, lines, until)

    @staticmethod
    def empty_frame(layout, part, left, top, right, bottom):
        """What flashes up before a message arrives, so large a part of it."""
        across = round((right.dots - left.dots) * (1 - part) / 2)
        down = round((bottom - top) * (1 - part) / 2)
        left, top, right, bottom = left + across, top + down, right - across, bottom - down
        frame = Sheet(layout, [])
        frame.box("text", left, top, right, top + 1)
        frame.box("text", left, bottom - 1, right, bottom)
        frame.box("text", left, top, left + 1, bottom)
        frame.box("text", right - 1, top, right, bottom)
        return frame


def rows_of(page):
    """The rows of a window, from one page of the story."""
    huge, giant = any(line.get("huge") for line in page["lines"]), "giant" in page["buttons"][0]
    below = 5 if huge else 7 if giant else 10  # huge things need the room that is otherwise air

    def picture(line):
        return Picture(line["picture"], page.get("picture", {})) if "picture" in line else None

    def block(line, before, after):
        kind = next(kind for kind in GAPS if kind in line)
        gap = line.get("gap", GAPS[kind] // (2 if huge else 1))
        if kind == "table":
            return Table(line, gap, picture(line), before)
        return Words(kind, line, gap, picture(after) if "table" in after else None)

    middle, lines = [], []
    for before, line, after in zip([{}, *page["lines"]], page["lines"], [*page["lines"][1:], {}]):
        if "alarm" in line or "field" in line:
            middle += [Body(lines, below)] * bool(lines) + [Field(line, picture(line))]
            lines = []
        else:
            lines.append(block(line, lines[-1] if lines and "table" not in before else None, after))
    buttons = [Buttons([some], small=True) for some in page["buttons"][1:]] if giant else []
    buttons = [Giant(page["buttons"][0]), *buttons] if giant else [Buttons(page["buttons"])]
    # All slices can change their layout at the same width only if their shares are halves of the row
    # or if all of them are odd 16ths. See Window.begin.
    x = 50 if buttons[0].links[0][0] == 50 else 18.75
    top = [Title(page["title"], page.get("close"), x)]
    if "pictures" in page:
        some = [Picture(name, page.get("picture", {})) for name in page["pictures"]]
        top.insert(0, Stage(some))
    if "messages" in page:
        some = [(m["from"], m["text"], picture(m)) for m in page["messages"]]
        free = "close" not in page and "pictures" not in page
        top.insert(0, Messages(some, page["title"] if free else None))
    return [*top, *middle, Body(lines, below), *buttons, Status(page["status"])]


# ---------------------------------------------------------------- from dots to SVG


def path_data(loops, down):
    """Loops of corners as SVG path data, as short as it gets: only steps, no positions."""
    out, last = [], None
    for loop in loops:
        x, y = loop[0][0], loop[0][1] - down
        out.append(f"m{x - last[0]} {y - last[1]}".replace(" -", "-") if last else f"M{x} {y}")
        last = x, y
        for here, there in itertools.pairwise(loop):
            flat = here[1] == there[1]
            out.append(f"h{there[0] - here[0]}" if flat else f"v{there[1] - here[1]}")
        out.append("z")
    return "".join(out)


def dash_data(lines, down):
    """Straight lines through the middle of their dots, to be drawn as dashes one dot long."""
    out = []
    for (x, y), (to_x, to_y) in lines:
        if y == to_y:  # from right to left the first dot lies left of its corner
            out.append(f"M{x + (to_x < x)} {y - down + 0.5}H{to_x + (to_x < x)}")
        else:
            out.append(f"M{x + 0.5} {y - down}V{to_y - down}")
    return "".join(out)


@cache
def nudge(layout, percent):
    """px: moves everything that hangs from one place a little to the right. Without it an edge can
    fall into the middle of a screen pixel, where it is rounded one way in this slice or letter and
    the other way in the next."""
    if percent in (0, 100):
        return 0.15

    def closest(by):
        return min(
            abs(((percent / 100 * column + by + n * layout.dot) * density) % 1 - 0.5)
            for column in layout.usual
            for density in (1, 1.25, 1.5, 2)
            for n in range(8)
        )

    return max((n / 20 for n in range(-10, 11)), key=lambda by: (round(closest(by), 3), -abs(by)))


def seen_in(shape, layout, start, share, top, bottom):
    """The parts of a shape that reach into a slice, at any width the layout can be shown at."""
    edges = [
        (edge - shape.percent) / 100 * column / layout.dot
        for edge in (start, start + share)
        for column in layout.shown
    ]
    left, right = min(edges) - 1, max(edges) + 1
    for part in shape.parts:
        across, down = [x for x, _ in part], [y for _, y in part]
        if min(across) < right and max(across) > left and min(down) < bottom and max(down) >= top:
            yield part


def svg_of(sheet, start, share, top, bottom, night):
    """What can be seen of a sheet in a slice that begins at start % of the column and is share %
    wide, from the row top to the row bottom."""
    layout, seen = sheet.layout, []
    for shape in sheet.pile:
        if shape.begin and shape.begin.percent >= start + share:
            continue  # it is cut off before it reaches this slice
        if parts := list(seen_in(shape, layout, start, share, top, bottom)):
            by = nudge(layout, shape.percent)
            if shape.kind == "picture":
                by = sheet.steady.get(shape.percent, by)
            place = shape.percent, shape.begin or At(start, 0), by
            seen.append((place, (shape.colour, shape.kind, shape.every), parts))
    out = []
    for (percent, begin, by), group in itertools.groupby(seen, key=lambda item: item[0]):
        paths = []
        for (colour, kind, every), some in itertools.groupby(group, key=lambda item: item[1]):
            ink, parts = COLOURS[colour][night], [part for *_, parts in some for part in parts]
            if kind == "dots":
                dashes = f'stroke="{ink}" stroke-dasharray="1 {every - 1}"'
                paths.append(f'<path {dashes} d="{dash_data(parts, top)}"/>')
            else:
                mark = ' class="t"' if kind == "letters" else ""
                paths.append(f'<path{mark} fill="{ink}" d="{path_data(parts, top)}"/>')
        cut = begin.dots * layout.dot
        move = f"translate({by - cut:g})scale({layout.dot})"
        drawn = f'<g transform="{move}">{"".join(paths)}</g>'
        if x := (percent - begin.percent) / share * 100:
            drawn = f'<svg x="{x:.6g}%" overflow="visible">{drawn}</svg>'
        out.append(f'<svg x="{cut:g}">{drawn}</svg>' if cut else drawn)
    return "".join(out)


STYLE = (
    ".medium,.phone,.tiny{display:none}"
    "@media(max-width:%.2fpx){.wide{display:none}.medium{display:inline}}"
    "@media(max-width:%.2fpx){.medium{display:none}.phone{display:inline}}"
    "@media(max-width:%.2fpx){.phone{display:none}.tiny{display:inline}}"
    "path{shape-rendering:crispEdges}.phone .t,.tiny .t{shape-rendering:auto}"
)
ARRIVE = (
    ".a{animation:a step-end}@keyframes a{from{visibility:hidden}}"
    ".f{visibility:hidden;animation:f 50ms}@keyframes f{from,to{visibility:visible}}"
    "@media(prefers-reduced-motion:reduce){.a,.f{animation:none}}"
)


def arriving(sheet, view):
    """The messages as they are seen in a slice. Two empty frames flash up before each of them."""
    for number, (message, frames) in enumerate(sheet.arrivals):
        lands = FIRST + NEXT * number
        for n, frame in enumerate(frames):
            style = f"animation-delay:{lands - 100 + 50 * n}ms"
            yield f'<g class="f" style="{style}">{svg_of(frame, *view)}</g>'
        yield f'<g class="a" style="animation-duration:{lands}ms">{svg_of(message, *view)}</g>'


def slice_svg(sheets, start, share, y, height, begins, night):
    """One slice: it begins at start % of the row, is share % wide, and lies y px below the top.
    begins are the column widths at which each layout begins, px."""
    style = STYLE % tuple(begin * share / 100 - 0.05 for begin in begins)
    body, moves = [], False
    for sheet in sheets:
        name, dot = sheet.layout.name, sheet.layout.dot
        view = start, share, round(y / dot), round((y + height) / dot), night
        arrivals = "".join(arriving(sheet, view)) if y == 0 else ""
        moves = moves or bool(arrivals)
        body.append(f'<g class="{name}"><g id="{name}">{svg_of(sheet, *view)}{arrivals}</g></g>')
    # Columns narrower than the phone layout show it squeezed sideways. Only that takes a viewBox.
    size = f'viewBox="0 0 {begins[-1] * share / 100:g} {height}" preserveAspectRatio="none"'
    body.append(f'<svg class="tiny" {size}><use href="#{PHONE.name}"/></svg>')
    if moves:
        # What was display:none starts its motion again when it is shown, and Firefox never runs it
        # if that happens off the screen. So here the other layouts are only invisible.
        style = style.replace("display:none", "opacity:0").replace("display:inline", "opacity:1")
        style += ARRIVE
    head = f'<svg xmlns="http://www.w3.org/2000/svg" height="{height}">{MARK}'
    return f"{head}<style>{style}</style>{''.join(body)}</svg>\n"


# ---------------------------------------------------------------- the whole window


class Slice(NamedTuple):
    name: str
    share: float  # of the row, %
    height: int  # px, in all layouts
    to: str  # the page it leads to, or nothing
    alt: str
    light: str  # the SVG file by day
    dark: str  # and by night


# Screen pixels per px, and how much such screens count in Window.steady. Without that, the robot on
# the profile this was made for has a kink of one pixel in a browser window 1024 px wide.
SCREENS = {1: 4, 1.25: 1, 1.5: 1, 2: 4, 2.625: 1, 3: 4}


def on_screen(x, start, end, column, density):
    """The screen pixel on which x, px from the left edge of the column, lands in a slice that goes
    from start % to end % of it. A browser lays the slice out at its true width, then squeezes or
    stretches it until both its ends stand on whole pixels."""
    begin, stop = column * density * start / 100, column * density * end / 100
    first, last = math.floor(begin + 0.5), math.floor(stop + 0.5)
    return math.floor(first + (x * density - begin) * (last - first) / (stop - begin) + 0.5)


class Window:
    """Rows from top to bottom, drawn in all layouts and cut into bands of slices."""

    def __init__(self, page):
        self.rows = rows_of(page)
        self.bands = self.cut_into_bands()  # [(rows, their links, height in px), ...]
        self.misfits = []  # ((setting in the story, text or picture, what is wrong), layout)
        self.sheets = [self.draw(layout) for layout in LAYOUTS]

    def cut_into_bands(self):
        """Neighbours without a link share one slice. A band is as high as the layout that needs
        most. Where pictures on the edge need less room in one layout than in the others, the title
        hangs higher there, and the slice with the x is so much higher."""
        groups = []
        for row in self.rows:
            if groups and not row.links and not groups[-1][-1].links:
                groups[-1].append(row)
            else:
                groups.append([row])
        bands, begin, ends = [], 0, dict.fromkeys(LAYOUTS, 0)  # px
        for rows in groups:
            for layout in LAYOUTS:
                ends[layout] += sum(row.need(layout) for row in rows) * layout.dot
            loose = all(row.loose for row in rows)
            most = min if loose and isinstance(rows[-1], Stage) else max
            end = STEP * math.ceil(most(ends.values()) / STEP)
            links = rows[0].links or [(100, None, " ".join(row.alt for row in rows if row.alt))]
            bands.append((rows, links, end - begin))
            begin, ends = end, ends if loose else dict.fromkeys(LAYOUTS, end)
        return bands

    def tops(self, layout):
        """Where each row begins and the last one ends. The room that a band has to spare goes to
        the rows that can grow."""
        tops, y, end = [], 0, 0
        for rows, _, height in self.bands:
            end += round(height / layout.dot)
            spare = end - y - sum(row.need(layout) for row in rows)
            shares, passed = sum(row.grows for row in rows), 0
            for row in rows:
                tops.append(y + (spare * passed // shares if shares else 0))
                y += row.need(layout)
                passed += row.grows
            if not all(row.loose for row in rows):
                y = end
        return [*tops, y]

    def draw(self, layout):
        """The window as one sheet, and on it the messages that arrive later."""
        tops, sheet, kinds = self.tops(layout), Sheet(layout, []), [type(row) for row in self.rows]
        title, status = kinds.index(Title), kinds.index(Status)
        button = min(kinds.index(kind) for kind in (Giant, Buttons) if kind in kinds)
        sheet.floors = {"edge": tops[title], "button": tops[button] + layout.lift}
        sheet.end, left, right = tops[-1], layout.left, layout.right
        sheet.plate("face", left, tops[title], right, tops[-1] - SHADOW, shadow=True)
        inner = left + FRAME, tops[title + 1], right - FRAME, tops[status]
        sheet.plate("panel", *inner, rim=0, sunken=True)
        for n in [*range(title, len(self.rows)), *range(title)]:
            row, sheet.misfits = self.rows[n], []
            setting, sheet.place = row.part
            row.draw(sheet, tops[n], tops[n + 1] - tops[n])
            self.misfits += [((setting, *misfit), layout) for misfit in sheet.misfits]
        return sheet

    def steady(self, sheet):
        """{percent: px}: how far to move the pictures that hang from there. Where a picture runs
        from one slice into one of another width, its upright lines can jump by a screen pixel. This
        tries all small moves and takes the one with the fewest jumps at the usual widths."""
        layout, lines, y, above = sheet.layout, {}, 0, None
        for _, links, height in self.bands:
            ends = itertools.accumulate((share for share, *_ in links), initial=0)
            below = tuple(itertools.pairwise(ends))
            for shape in sheet.pile if above and above != below else []:
                for loop in shape.parts if shape.kind == "picture" else []:
                    for (x, here), (to_x, there) in itertools.pairwise([*loop, loop[0]]):
                        if x == to_x and min(here, there) < y / layout.dot < max(here, there):
                            lines.setdefault(shape.percent, set()).add((x, above + below))
            y, above = y + height, below

        def jumps(percent, by):
            count, places = 0, itertools.product(layout.usual, lines[percent], SCREENS)
            for column, (dots, slices), density in places:
                x = percent / 100 * column + dots * layout.dot
                here = [(a, b) for a, b in slices if a <= x / column * 100 < b]
                spots = {on_screen(x + by, a, b, column, density) for a, b in here}
                count += SCREENS[density] * (len(spots) > 1)
            return count

        def best(percent):  # its neighbours count too, because browsers calculate in 64ths of a px
            found = [jumps(percent, n / 50) for n in range(-26, 27)]
            near = [a + 2 * b + c for a, b, c in zip(found, found[1:], found[2:])]
            return min(range(-25, 26), key=lambda n: (near[n + 25], abs(n))) / 50

        return {percent: best(percent) for percent in lines}

    def begin(self, layout):
        """The first column width at which this window shows a layout, px. Browsers round the width
        of a slice to whole px before they look at the @media rules, so it has to be a width at which
        the rounded width of every slice grows. At others some would change before the rest."""
        shares = {share for _, links, _ in self.bands for share, *_ in links}

        def rounded(column):
            return [int(column * share / 100 + 0.5) for share in shares]

        return next(
            begin
            for begin in range(*layout.shown)
            if all(now > before for now, before in zip(rounded(begin), rounded(begin - 1)))
        )

    def slices(self):
        """The bands from top to bottom, each a list of slices from left to right."""
        begins, y = [self.begin(WIDE), self.begin(MEDIUM), PHONE.shown[0]], 0
        for sheet in self.sheets:
            sheet.steady = self.steady(sheet)
        for number, (_, links, height) in enumerate(self.bands, 1):
            band, start = [], 0
            for letter, (share, to, alt) in zip("ab" if len(links) > 1 else [""], links):
                place = self.sheets, start, share, y, height, begins
                files = slice_svg(*place, night=False), slice_svg(*place, night=True)
                band.append(Slice(f"{number}{letter}", share, height, to, alt, *files))
                start += share
            yield band
            y += height
