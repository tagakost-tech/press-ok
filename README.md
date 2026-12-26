<!--Made by press-ok-->
<p id="move"><picture><source media="(prefers-color-scheme: dark)" srcset="window/1-dark.svg"><img src="window/1-light.svg" width="100%" height="504" align="top" alt="Cat: The cat has left. Cat: The cat has come back. A window called Keyboard. Now there are two. Two grumpy cats, exactly alike, on one keyboard. You can&#x27;t undo a cat. Cats before: 1. Cats now: 2 (marked)."></picture><br><a href="https://github.com/tagakost-tech/press-ok/blob/sleep/README.md#sleep"><picture><source media="(prefers-color-scheme: dark)" srcset="window/2a-dark.svg"><img src="window/2a-light.svg" width="68.75%" height="84" align="top" alt="Let them sleep"></picture></a><picture><source media="(prefers-color-scheme: dark)" srcset="window/2b-dark.svg"><img src="window/2b-light.svg" width="31.25%" height="84" align="top" alt="Undo (greyed out)"></picture><br><picture><source media="(prefers-color-scheme: dark)" srcset="window/3-dark.svg"><img src="window/3-light.svg" width="100%" height="48" align="top" alt="Moved. 2 cats."></picture></p>

## You pressed a button in a README

This is the page behind "Move the cat". It lives on its own branch, and the button is a link to it.

The small windows on top come from these lines. They arrive one after the other, once, and stand still from the start for people who asked their computer for less motion.

```toml
messages = [
  { from = "Cat", text = "The cat has left." },
  { from = "Cat", text = "The cat has come back." },
]
```

The red field, the sentence and the table look like this in the story:

```toml
  { alarm = "Now there are two.", picture = "cats" },
  { line = "You can't undo a cat." },
  { table = [
    ["Cats before", "1"],
    ["Cats now", "2"],
  ], marked = 2 },
```

And this is the grey button. Without a `to` it can't be pressed. That is how cats work.

```toml
  { text = "Undo" },
```

[Back to the start](https://github.com/tagakost-tech/press-ok/blob/main/README.md#main)
