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

[Back to the start]({page:main})
