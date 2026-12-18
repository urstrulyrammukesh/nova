# Installing NOVA

NOVA needs **Python 3.10 or newer** and nothing else (no third-party packages).

## macOS / Linux

```bash
cd NOVA
./bin/nova version
```

To type plain `nova` from anywhere, add the launcher folder to your PATH
(put the line in `~/.zshrc` to make it permanent):

```bash
export PATH="/path/to/NOVA/bin:$PATH"
```

## Windows

```bat
cd NOVA
bin\nova.cmd version
```

## Without the launcher

From the `NOVA` folder: `python3 -m nova run examples/hello.nova`.

## Installing as a package (optional)

`pyproject.toml` defines a `nova` console command. `pip install .` (or
`pip install -e .` for development) installs it into the active Python
environment; pip will fetch the `setuptools` build backend if it isn't present.

## Running the tests

```bash
python3 -m unittest discover -s tests
```

## VS Code

### Install the extension (recommended)

The repository includes a ready-built package, `editor/nova-lang-0.2.1.vsix`.
Install it once:

```bash
code --install-extension editor/nova-lang-0.2.1.vsix
```

or, in VS Code, open the Extensions view, click **…** → **Install from VSIX…**
and pick the file. (If `code` isn't on your PATH, run **Shell Command: Install
'code' command in PATH** from the Command Palette, or use the menu route.)

To rebuild the package after changing the extension (no Node needed):

```bash
python3 editor/package_vsix.py
```

The extension is not on the VS Code Marketplace yet.

### Try it from source instead

1. Open the `NOVA` folder in VS Code.
2. Run and Debug → **Try the NOVA extension** (F5). A second VS Code window
   opens with the extension loaded.

### Using it

Open any `.nova` file: it is highlighted, problems are underlined on save,
   and the ▶ button in the editor title (or Cmd+F5) runs it in the integrated terminal.
   **Format Document** (Shift+Option+F) runs `nova format`; turn on
   `"editor.formatOnSave": true` to format every time you save.

Without the extension you can still run the current file with
**Terminal → Run Build Task** (task "NOVA: run current file"), or type
`./bin/nova run examples/hello.nova` in the integrated terminal.
