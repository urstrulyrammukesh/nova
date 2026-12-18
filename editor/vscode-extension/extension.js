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

function activate(context) {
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
