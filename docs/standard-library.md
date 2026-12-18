# NOVA Standard Library (v0.1)

## Core builtins (always available)

| Function | Description |
|---|---|
| `show(values...)` | Print values separated by spaces, then a newline. |
| `ask(prompt?)` | Print the prompt, read one line of input, return it as a String (`null` at end of input). |
| `length(x)` | Items in a String, List or Map. |
| `type_of(x)` | `"Int"`, `"Float"`, `"String"`, `"Bool"`, `"Null"`, `"List"`, `"Map"`, `"Function"`, `"Module"`. |
| `to_text(x)` | Any value as a String. |
| `to_int(x)` | Float (truncates), String or Bool to Int. |
| `to_float(x)` | Int or String to Float. |
| `range(end)`, `range(start, end)`, `range(start, end, step)` | List of Ints (end excluded). |
| `append(list, item)` | Add to the end of a list (in place). |
| `keys(map)`, `values(map)` | Lists of a map's keys / values. |
| `has_key(map, key)` | `true` if the key exists. |
| `assert(condition, message?)` | Runtime error if the condition is `false`. |

## `import math`

`pi`, `e`, `sqrt(x)`, `power(base, exp)`, `abs(x)`, `round(x)` (half away from
zero, returns Int), `round(x, digits)` (returns Float), `floor(x)`, `ceil(x)`,
`random()` (Float in [0, 1)), `random_int(low, high)` (inclusive),
`min(a, b, ...)` / `min(list)`, `max(a, b, ...)` / `max(list)`.

## `import strings`

`uppercase(s)`, `lowercase(s)`, `trim(s)`, `split(s)` (whitespace) /
`split(s, sep)`, `join(list, sep?)`, `replace(s, old, new)`, `contains(s, part)`,
`starts_with(s, prefix)`, `ends_with(s, suffix)`, `find(s, part)` (index or -1),
`repeat_text(s, n)`.

## `import lists`

In place: `append(list, x)`, `remove(list, x)` (first equal item; returns Bool),
`remove_at(list, i)` (returns the item), `insert(list, i, x)`, `pop(list)`.
New list: `sort(list)` (only numbers or only Strings), `reverse(list)`, `copy(list)`.
Queries: `length(list)`, `contains(list, x)`, `index_of(list, x)` (or -1).

## `import collections` (written in NOVA)

Source: `nova/stdlib/collections.nova`.
`sum(list)`, `average(list)`, `map_list(list, fn)`, `filter_list(list, fn)`,
`reduce(list, fn, start)`, `count_if(list, fn)`, `unique(list)`, `flatten(lists)`.

## `import json`

`parse_json(text)` → NOVA values (objects become Maps), `encode_json(value, indent?)` → String.

## `import time`

`current_time()` → `"HH:MM:SS"` (local), `date()` → `"YYYY-MM-DD"` (local),
`timestamp()` → seconds since 1970 as Float, `sleep(seconds)`.

## `import filesystem` — touches real files

`read_file(path)`, `write_file(path, text)` (creates or **overwrites**),
`append_file(path, text)`, `exists(path)`, `list_directory(path?)`.

Relative paths are relative to the directory `nova` was started from.
Files are read and written as UTF-8 text.

### Security model (current)

- Filesystem access is only possible through an explicit `import filesystem`,
  so a reader can see at the top of a file whether it touches the disk.
- There is no sandbox yet: an imported filesystem module has the same file
  permissions as the user running `nova`. Only run NOVA programs you trust.
- Planned: a permission flag (`nova run --allow-fs=...`), and a capability
  model for packages and native extensions.
