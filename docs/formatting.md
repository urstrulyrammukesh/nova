# Formatting NOVA code

`nova format` rewrites programs in one standard style, so every NOVA file looks the same.

```bash
nova format main.nova          # rewrite one file
nova format .                  # every .nova file in this folder and below
nova format --check .          # list files that need formatting; exit code 1 if any
nova format main.nova --stdout # print the result, don't write
nova format -                  # read standard input, write standard output (editors use this)
```

## The style

- 4 spaces per indentation level. One-line blocks (`when ok: show(1)`) are expanded.
- One space around operators and `=`; `, ` between items; `"key": value` in maps.
- Number and string literals stay exactly as you wrote them (`1_000`, `'quotes'`, escapes).
- Parentheses you wrote are kept; none are added.
- Several blank lines become one; blocks never start with a blank line.
- Top-level functions get a blank line before and after them. A comment
  directly above a function stays attached to it.
- A list, map or call written with items on separate lines (or with a comment
  on its own line inside it) is printed one item per line, with a trailing comma.
  Otherwise it stays on one line.
- Long lines are **not** wrapped yet.

## Comments

Every comment is kept. Comments on their own line stay on their own line at the
indentation of the block they are in; end-of-line comments stay at the end of
their line, two spaces after the code.

## Safety

After formatting, NOVA parses the result again and compares it with the
original: the syntax tree must be identical and every comment must still be
there. If not, it reports a "Format error" and the file is left unchanged.
Files with syntax errors are never changed.

## Example

Before:

```nova
let   x=1+2*3   # trailing
function   add(a,b) :
  return (a+b)*2
when x>3 : show( add(x, 1) )
```

After `nova format`:

```nova
let x = 1 + 2 * 3  # trailing

function add(a, b):
    return (a + b) * 2

when x > 3:
    show(add(x, 1))
```
