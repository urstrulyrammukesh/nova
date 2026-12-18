# NOVA for Visual Studio Code

Language support for [NOVA](https://github.com/urstrulyrammukesh/nova), a readable, strongly typed programming language.

## Features

- Syntax highlighting for `.nova` files
- Snippets (`function`, `when`, `for`, `repeat`, `while` and more)
- Completion for keywords, built-in functions and standard library modules
- Problems from `nova check` shown as red underlines when you open or save a file
- **Format Document** using `nova format`
- **NOVA: Run File** (the ▶ button in the editor title, or `Cmd+F5` / `Ctrl+F5`) runs the file in the integrated terminal

## Requirements

The extension calls the `nova` command. In the NOVA repository it uses `bin/nova` automatically.
Elsewhere, install NOVA (`pip install .` in the repository) or set **nova.command** in Settings.
NOVA needs Python 3.10 or newer.

## Settings

| Setting | Default | What it does |
| --- | --- | --- |
| `nova.command` | empty | Command used to run NOVA. Empty means `bin/nova` from the workspace if present, otherwise `nova` on your PATH. |
| `nova.diagnosticsOnSave` | `true` | Run `nova check` on open and save. |

## Learn NOVA

Read the free book, *NOVA: The Language Book*: https://urstrulyrammukesh.vercel.app/assets/NOVA-Book.pdf
