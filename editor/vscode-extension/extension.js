// NOVA language support for VS Code.
// Plain JavaScript (no build step): commands, diagnostics via `nova check --json`,
// formatting via `nova format -`, and keyword/builtin completion.

const vscode = require("vscode");
const cp = require("child_process");
const fs = require("fs");
const path = require("path");

const KEYWORDS = [
  "let", "const", "function", "return", "when", "otherwise", "while", "repeat", "for", "in",
  "break", "continue", "pass", "import", "as", "true", "false", "null", "and", "or", "not",
];
const BUILTINS = {
  show: "show(values...) - print values separated by spaces",
  ask: "ask(prompt) - read a line of text from the user",
  length: "length(value) - number of items in a String, List or Map",
  type_of: "type_of(value) - name of the value's type",
  to_text: "to_text(value) - convert to String",
  to_int: "to_int(value) - convert to Int",
  to_float: "to_float(value) - convert to Float",
  range: "range(end) / range(start, end, step) - list of Ints",
  append: "append(list, item) - add to the end of a list",
  keys: "keys(map) - list of keys",
  values: "values(map) - list of values",
  has_key: "has_key(map, key) - true if the key exists",
  assert: "assert(condition, message) - stop with an error if false",
};
const MODULES = ["math", "strings", "lists", "filesystem", "json", "time", "collections"];
const TYPES = ["Int", "Float", "Number", "String", "Bool", "Null", "List", "Map", "Function", "Any"];

/** The shell command used to invoke NOVA, as [program, ...args]. */
function novaCommand(fileUri) {
  const configured = vscode.workspace.getConfiguration("nova").get("command");
  if (configured && configured.trim()) {
    return configured.trim().split(/\s+/);
  }
  const folder = fileUri && vscode.workspace.getWorkspaceFolder(fileUri);
  if (folder) {
    const launcher = path.join(folder.uri.fsPath, "bin", process.platform === "win32" ? "nova.cmd" : "nova");
    if (fs.existsSync(launcher)) {
      return [launcher];
    }
  }
  return ["nova"];
}

function shellQuote(s) {
  if (process.platform === "win32") {
    return `"${s.replace(/"/g, '""')}"`;
  }
  return `'${s.replace(/'/g, "'\\''")}'`;
}

let terminal;

async function runFile() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.languageId !== "nova") {
    vscode.window.showWarningMessage("Open a .nova file to run it.");
    return;
  }
  const doc = editor.document;
  if (doc.isUntitled) {
    vscode.window.showWarningMessage("Save the file before running it.");
    return;
  }
  if (doc.isDirty) {
    await doc.save();
  }
  if (!terminal || terminal.exitStatus !== undefined) {
    terminal = vscode.window.createTerminal("NOVA");
  }
  const cmd = novaCommand(doc.uri).map(shellQuote).join(" ");
  terminal.show(true);
  terminal.sendText(`${cmd} run ${shellQuote(doc.fileName)}`);
}

function checkDocument(doc, collection) {
  if (doc.languageId !== "nova" || doc.isUntitled) {
    return;
  }
  const [program, ...baseArgs] = novaCommand(doc.uri);
  const args = [...baseArgs, "check", doc.fileName, "--json"];
  const cwd = path.dirname(doc.fileName);
  cp.execFile(program, args, { cwd, timeout: 15000 }, (err, stdout) => {
    let report;
    try {
      report = JSON.parse(stdout);
    } catch (e) {
      if (err && err.code === "ENOENT") {
        vscode.window.showWarningMessage(
          "NOVA: could not find the 'nova' command. Set 'nova.command' in your settings.");
      }
      return;
    }
    const diagnostics = report.errors.map((e) => {
      const line = Math.max((e.line || 1) - 1, 0);
      const col = Math.max((e.column || 1) - 1, 0);
      const lineText = line < doc.lineCount ? doc.lineAt(line).text : "";
      const match = /^[A-Za-z0-9_."']+/.exec(lineText.slice(col));
      const end = col + (match ? match[0].length : 1);
      const message = e.hint ? `${e.message}\n${e.hint}` : e.message;
      const d = new vscode.Diagnostic(new vscode.Range(line, col, line, end), message,
        vscode.DiagnosticSeverity.Error);
      d.source = `nova (${e.kind})`;
      return d;
    });
    collection.set(doc.uri, diagnostics);
  });
}

/** Format a document by piping its text through `nova format -`. */
function formatDocument(doc) {
  return new Promise((resolve) => {
    const [program, ...baseArgs] = novaCommand(doc.uri);
    const cwd = doc.isUntitled ? undefined : path.dirname(doc.fileName);
    const child = cp.spawn(program, [...baseArgs, "format", "-"], { cwd });
    let out = "";
    let err = "";
    child.stdout.on("data", (d) => { out += d; });
    child.stderr.on("data", (d) => { err += d; });
    child.on("error", () => {
      vscode.window.showWarningMessage("NOVA: could not run 'nova format'. Set 'nova.command' in your settings.");
      resolve([]);
    });
    child.on("close", (code) => {
      if (code !== 0) {
        // Invalid code cannot be formatted; leave the document untouched.
        const first = err.split("\n")[0];
        if (first) vscode.window.setStatusBarMessage(`NOVA format: ${first}`, 5000);
        resolve([]);
        return;
      }
      const text = doc.getText();
      if (out === text) {
        resolve([]);
        return;
      }
      const whole = new vscode.Range(doc.positionAt(0), doc.positionAt(text.length));
      resolve([vscode.TextEdit.replace(whole, out)]);
    });
    child.stdin.end(doc.getText());
  });
}

function completionItems() {
  const items = [];
  for (const k of KEYWORDS) {
    items.push(new vscode.CompletionItem(k, vscode.CompletionItemKind.Keyword));
  }
  for (const [name, doc] of Object.entries(BUILTINS)) {
    const item = new vscode.CompletionItem(name, vscode.CompletionItemKind.Function);
    item.detail = doc;
    item.insertText = new vscode.SnippetString(`${name}($1)`);
    items.push(item);
  }
  for (const m of MODULES) {
    items.push(new vscode.CompletionItem(m, vscode.CompletionItemKind.Module));
  }
  for (const t of TYPES) {
    items.push(new vscode.CompletionItem(t, vscode.CompletionItemKind.TypeParameter));
  }
  return items;
}

// ---------------------------------------------------------------------------
// The NOVA panel: the NOVA icon in the Activity Bar opens this tree.

const BOOK_URL = "https://urstrulyrammukesh.vercel.app/assets/NOVA-Book.pdf";
const REPO_URL = "https://github.com/urstrulyrammukesh/nova";

function firstFolderUri() {
  const folders = vscode.workspace.workspaceFolders;
  return folders && folders.length ? folders[0].uri : undefined;
}

/** Open a doc from the workspace if it has one (the NOVA repo does), else on GitHub. */
async function openDoc(rel) {
  const folder = firstFolderUri();
  if (folder) {
    const local = vscode.Uri.joinPath(folder, ...rel.split("/"));
    if (fs.existsSync(local.fsPath)) {
      await vscode.commands.executeCommand("markdown.showPreview", local);
      return;
    }
  }
  await vscode.env.openExternal(vscode.Uri.parse(`${REPO_URL}/blob/main/${rel}`));
}

function novaVersion() {
  return new Promise((resolve) => {
    const [program, ...args] = novaCommand(firstFolderUri());
    cp.execFile(program, [...args, "version"], { timeout: 10000 }, (err, stdout) => {
      resolve(err ? undefined : stdout.trim());
    });
  });
}

function action(label, icon, command, opts = {}) {
  const item = new vscode.TreeItem(label, vscode.TreeItemCollapsibleState.None);
  item.iconPath = new vscode.ThemeIcon(icon);
  if (command) item.command = { command, title: label, arguments: opts.args || [] };
  if (opts.description) item.description = opts.description;
  item.tooltip = opts.tooltip || label;
  return item;
}

class NovaPanel {
  constructor() {
    this._changed = new vscode.EventEmitter();
    this.onDidChangeTreeData = this._changed.event;
    this.version = undefined;
    novaVersion().then((v) => { this.version = v; this.refresh(); });
  }

  refresh() {
    this._changed.fire(undefined);
  }

  getTreeItem(item) {
    return item;
  }

  async getChildren(parent) {
    if (!parent) {
      const group = (label, key, icon) => {
        const g = new vscode.TreeItem(label, vscode.TreeItemCollapsibleState.Expanded);
        g.key = key;
        g.iconPath = new vscode.ThemeIcon(icon);
        return g;
      };
      return [
        group("Current file", "current", "file-code"),
        group("NOVA files", "files", "files"),
        group("Tools", "tools", "tools"),
        group("Learn", "learn", "book"),
      ];
    }
    if (parent.key === "current") {
      const editor = vscode.window.activeTextEditor;
      const isNova = editor && editor.document.languageId === "nova";
      const name = isNova ? path.basename(editor.document.fileName) : "open a .nova file";
      return [
        action("Run", "play", "nova.runFile", { description: name, tooltip: "Run the current file in the terminal (Cmd+F5)" }),
        action("Check", "check", "nova.checkFile", { tooltip: "Find problems without running" }),
        action("Format", "sparkle", "nova.formatFile", { tooltip: "Format with nova format" }),
      ];
    }
    if (parent.key === "files") {
      const uris = await vscode.workspace.findFiles("**/*.nova", "**/{node_modules,.git}/**", 200);
      if (!uris.length) {
        return [action("No .nova files yet: create one", "new-file", "nova.newFile")];
      }
      uris.sort((a, b) => vscode.workspace.asRelativePath(a).localeCompare(vscode.workspace.asRelativePath(b)));
      return uris.map((uri) => {
        const rel = vscode.workspace.asRelativePath(uri);
        const item = new vscode.TreeItem(path.basename(rel), vscode.TreeItemCollapsibleState.None);
        item.resourceUri = uri;
        item.iconPath = vscode.Uri.joinPath(this.extensionUri, "media", "nova-file.svg");
        item.description = path.dirname(rel) === "." ? "" : path.dirname(rel);
        item.command = { command: "vscode.open", title: "Open", arguments: [uri] };
        item.tooltip = rel;
        return item;
      });
    }
    if (parent.key === "tools") {
      return [
        action("New NOVA file", "new-file", "nova.newFile"),
        action("Open REPL", "terminal", "nova.openRepl", { tooltip: "Interactive NOVA shell in the terminal" }),
        action("Version", "info", undefined, { description: this.version || "nova command not found" }),
      ];
    }
    if (parent.key === "learn") {
      return [
        action("Read the NOVA book (PDF)", "book", "nova.openBook"),
        action("Language reference", "symbol-keyword", "nova.openDoc", { args: ["docs/language-reference.md"] }),
        action("Standard library", "library", "nova.openDoc", { args: ["docs/standard-library.md"] }),
        action("Tutorials", "mortar-board", "nova.openDoc", { args: ["docs/tutorials.md"] }),
        action("NOVA on GitHub", "github", "nova.openUrl", { args: [REPO_URL] }),
      ];
    }
    return [];
  }
}

let replTerminal;

function openRepl() {
  if (!replTerminal || replTerminal.exitStatus !== undefined) {
    const cmd = novaCommand(firstFolderUri()).map(shellQuote).join(" ");
    replTerminal = vscode.window.createTerminal({ name: "NOVA REPL" });
    replTerminal.sendText(`${cmd} repl`);
  }
  replTerminal.show();
}

async function newFile() {
  const doc = await vscode.workspace.openTextDocument({
    language: "nova",
    content: 'let name = "NOVA"\n\nfunction greet(person):\n    show("Welcome to " + person)\n\ngreet(name)\n',
  });
  await vscode.window.showTextDocument(doc);
}

async function formatFile() {
  const editor = vscode.window.activeTextEditor;
  if (!editor || editor.document.languageId !== "nova") {
    vscode.window.showWarningMessage("Open a .nova file to format it.");
    return;
  }
  await vscode.commands.executeCommand("editor.action.formatDocument");
}

function activate(context) {
  const panel = new NovaPanel();
  panel.extensionUri = context.extensionUri;
  const watcher = vscode.workspace.createFileSystemWatcher("**/*.nova", false, true, false);
  context.subscriptions.push(
    vscode.window.registerTreeDataProvider("nova.home", panel),
    watcher,
    watcher.onDidCreate(() => panel.refresh()),
    watcher.onDidDelete(() => panel.refresh()),
    vscode.window.onDidChangeActiveTextEditor(() => panel.refresh()),
    vscode.commands.registerCommand("nova.refreshPanel", () => panel.refresh()),
    vscode.commands.registerCommand("nova.formatFile", formatFile),
    vscode.commands.registerCommand("nova.newFile", newFile),
    vscode.commands.registerCommand("nova.openRepl", openRepl),
    vscode.commands.registerCommand("nova.openBook", () => vscode.env.openExternal(vscode.Uri.parse(BOOK_URL))),
    vscode.commands.registerCommand("nova.openDoc", openDoc),
    vscode.commands.registerCommand("nova.openUrl", (url) => vscode.env.openExternal(vscode.Uri.parse(url)))
  );

  const collection = vscode.languages.createDiagnosticCollection("nova");
  const staticItems = completionItems();
  const enabled = () => vscode.workspace.getConfiguration("nova").get("diagnosticsOnSave");

  context.subscriptions.push(
    collection,
    vscode.commands.registerCommand("nova.runFile", runFile),
    vscode.commands.registerCommand("nova.checkFile", () => {
      const editor = vscode.window.activeTextEditor;
      if (editor) {
        checkDocument(editor.document, collection);
      }
    }),
    vscode.workspace.onDidOpenTextDocument((d) => enabled() && checkDocument(d, collection)),
    vscode.workspace.onDidSaveTextDocument((d) => enabled() && checkDocument(d, collection)),
    vscode.workspace.onDidCloseTextDocument((d) => collection.delete(d.uri)),
    vscode.languages.registerDocumentFormattingEditProvider("nova", {
      provideDocumentFormattingEdits: formatDocument,
    }),
    vscode.languages.registerCompletionItemProvider("nova", {
      provideCompletionItems(document) {
        // Offer names declared in this file alongside keywords and builtins.
        const seen = new Set();
        const local = [];
        const re = /\b(?:let|const|function|for)\s+([A-Za-z_][A-Za-z0-9_]*)/g;
        let m;
        const text = document.getText();
        while ((m = re.exec(text)) !== null) {
          if (!seen.has(m[1])) {
            seen.add(m[1]);
            local.push(new vscode.CompletionItem(m[1], vscode.CompletionItemKind.Variable));
          }
        }
        return [...staticItems, ...local];
      },
    })
  );
  vscode.workspace.textDocuments.forEach((d) => enabled() && checkDocument(d, collection));
}

function deactivate() {}

module.exports = { activate, deactivate };
