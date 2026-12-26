<!--Made by press-ok-->
<p id="main"><picture><source media="(prefers-color-scheme: dark)" srcset="window/1-dark.svg"><img src="window/1-light.svg" width="100%" height="60" align="top" alt="A grumpy cat lies on the edge of the window."></picture><br><picture><source media="(prefers-color-scheme: dark)" srcset="window/2a-dark.svg"><img src="window/2a-light.svg" width="50%" height="84" align="top" alt="A window called Keyboard."></picture><a href="https://www.github.com/tagakost-tech/press-ok/blob/sleep/README.md#sleep"><picture><source media="(prefers-color-scheme: dark)" srcset="window/2b-dark.svg"><img src="window/2b-light.svg" width="50%" height="84" align="top" alt="Close the window"></picture></a><br><picture><source media="(prefers-color-scheme: dark)" srcset="window/3-dark.svg"><img src="window/3-light.svg" width="100%" height="180" align="top" alt="There is a cat on your keyboard. It has been sitting on the letter g for a while."></picture><br><a href="https://www.github.com/tagakost-tech/press-ok/blob/move/README.md#move"><picture><source media="(prefers-color-scheme: dark)" srcset="window/4a-dark.svg"><img src="window/4a-light.svg" width="50%" height="84" align="top" alt="Move the cat"></picture></a><a href="https://www.github.com/tagakost-tech/press-ok/blob/sleep/README.md#sleep"><picture><source media="(prefers-color-scheme: dark)" srcset="window/4b-dark.svg"><img src="window/4b-light.svg" width="50%" height="84" align="top" alt="Let it sleep"></picture></a><br><picture><source media="(prefers-color-scheme: dark)" srcset="window/5-dark.svg"><img src="window/5-light.svg" width="100%" height="48" align="top" alt="gggggggggggggggggggg. 1 cat."></picture></p>

# press-ok

One text file becomes old-desktop windows that people can press inside a GitHub README. [Make your own](#make-your-own).

Go on, press something. Every button up there is a link, and every page behind it is another README. There is no script, no bot and no login. The window is a stack of pictures, drawn by a small Python program.

This page is its own example, made from [`example/story.toml`](example/story.toml):

```toml
[main]
title = "Keyboard"
close = "sleep"
pictures = ["cat"]
status = ["gggggggggggggggggggg", "1 cat"]
below = "main.md"
lines = [
  { big = "There is a cat on your keyboard." },
  { text = "It has been sitting on the letter g for a while." },
]
buttons = [
  { text = "Move the cat", to = "move", first = true },
  { text = "Let it sleep", to = "sleep" },
]
```

## Make your own

You need Python 3.11 or newer and nothing else. On a Mac the command is `python3`.

1. Copy the folder `example` and call it `mine`.
2. Change the words in `mine/story.toml`. `user` is your GitHub name, `repo` the name of your repository. For a profile, take out the line with `repo`.
3. Replace everything in the `.md` files too. It stands under the windows. Keep 25 lines in each, counting the empty ones, so that GitHub can scroll the window to the top.
4. Run `python press_ok.py mine/story.toml out`.
5. Open `out/look.html` and press everything. It shows the texts as you wrote them.

If a word doesn't fit or a button leads nowhere, the program says where and why, and writes nothing. Change your words in `mine`, never in `out`. The next run replaces them there.

## What a window can hold

| On a page | What it is |
| --- | --- |
| `title` | the words in the bar at the top |
| `close` | the page behind the x |
| `status` | one or two short texts at the bottom |
| `below` | the file with the text under the window |
| `messages` | small windows that arrive on top, each with `from` and `text` |
| `pictures` | drawings on the upper edge of the window |
| `together` | words that should stay on one line |

| In `lines` | What it is |
| --- | --- |
| `name` | a small coloured line |
| `big` | the headline. `then = "..."` adds a smaller end |
| `text` | ordinary text |
| `line` | a sentence that has to stand out |
| `alarm` | a sentence on red. `picture = "cat"` puts a picture beside it |
| `table` | rows of two. `marked = 2` makes the second one stick out |

`field = "teal"` or `"grey"` gives an `alarm` or a `big` line another colour, and `huge = true` makes it stick out of the window.

A button has a `text`, and `to` names the page it leads to. Without `to` it is grey. `first = true` makes it blue. `giant` instead of `text` makes it as wide as the page, for one short word in capitals.

All pictures are in [`pictures.txt`](pictures.txt), and the file says how to draw your own. To move the cat, change its lines at the end of the story. Here its middle is 200 dots from the right, and 25 rows hang over the edge:

```toml
[main.picture.cat]
alt = "A grumpy cat lies on the edge of the window."
wide = { right = 200, edge = 25 }
```

`wide` is for big screens, `medium` for small laptops, `phone` for phones. `left` or `middle` can replace `right`, and `button` can replace `edge`.

In the `.md` files, `{page:sleep}` becomes the address of a page. Write `{{word}}` for a word in braces that should stay.

## Put it online

You need git and a GitHub account. Every folder in `out` becomes one branch of the same repository.

On GitHub, make a new, empty, private repository with the name from `repo`. For a profile it has the same name as your GitHub account.

If you already have a profile, keep its repository. Copy `README.md` and `window` from `out/main` into your own copy of it, commit and push. The old page stays in its history. Then go on with the second page in `out/move`.

The first page goes online like this:

```
cd out/main
git init -b main
git add .
git commit -m "My first window"
git remote add origin https://github.com/YOU/REPOSITORY
git push -u origin main
```

Every other page goes the same way, here the one called `move`:

```
cd ../move
git init -b move
git add .
git commit -m "My next window"
git remote add origin https://github.com/YOU/REPOSITORY
git push -u origin move
```

Press through your pages while only you can see them, then make the repository public. A profile shows its first page only once it is public.

To change something later, run the program again, then add, commit and push in the folders that changed.

## What it can't do

- **Know who pressed what.** A page doesn't remember the page before it. GitHub tells you how often a page was opened, never by whom.
- **Let people type.** Buttons are all there is.
- **Write every alphabet.** English letters, digits and these signs are drawn in [`letters.txt`](letters.txt): `. , : ; ! ? … ' ’ " “ ” ( ) / - – + = * # @ & % $ £ €`. You can add your own.

## How it is tested

`python -m unittest` follows every button in the finished pages, your own in `mine` included. It fails if one leads nowhere, or if a letter sticks out of its window at any width from 238 to 1012 pixels.

`press_ok.py` checks the story and writes the pages, `window.py` and `slices.py` build the windows, and `dots.py` draws.

## Who made this

Claude, an AI, wrote the program, the tests, the drawings and this text, for [my profile](https://github.com/tagakost-tech). I chose the idea and the look, set the limits and decided what goes online.
