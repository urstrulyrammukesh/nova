# NOVA Language Reference (v0.1)

This is the specification of NOVA as **currently implemented**. Anything not
described here is not part of the language yet. Planned features are listed at
the end and are clearly marked.

## 1. Source files

- Extension `.nova`, UTF-8 text. `\r\n` and `\n` line endings are both accepted.
- Comments start with `#` and run to the end of the line.
- One statement per line.

## 2. Lexical structure

### Keywords

```
let const function return when otherwise while repeat for in
break continue pass import as true false null and or not
```

### Identifiers

A letter or `_`, followed by letters, digits or `_`. Case-sensitive.

### Literals

| Kind    | Examples                      | Notes                                         |
|---------|-------------------------------|-----------------------------------------------|
| Int     | `42`, `1_000_000`             | Arbitrary precision. `_` only between digits. |
| Float   | `3.14`, `2e3`, `1.5e-3`       | 64-bit IEEE 754.                              |
| String  | `"text"`, `'text'`            | Single line. Escapes: `\n \t \r \0 \\ \" \'`  |
| Bool    | `true`, `false`               |                                               |
| Null    | `null`                        |                                               |

### Operators and punctuation

```
+  -  *  /  //  %  **  ==  !=  <  >  <=  >=
=  +=  -=  *=  /=  ->  (  )  [  ]  {  }  ,  :  .
```

`&&`, `||` and `!` are rejected with a hint to use `and`, `or`, `not`.

### Indentation

Blocks are defined by indentation, as in Python:

- A line ending in `:` opens a block; the block's lines must be indented more
  than the line that opened it, all by the same amount.
- A block ends when a line returns to an outer indentation level. That level
  must exactly match an enclosing block.
- Indent with spaces only. Tabs in indentation are an error.
- Blank lines and comment-only lines don't affect indentation.
- Inside `()`, `[]` and `{}` line breaks and indentation are ignored, so
  lists, maps and argument lists may span several lines.
- A block may instead be a single simple statement on the same line:
  `when done: show("ok")`.

## 3. Grammar

EBNF. `NEWLINE`, `INDENT` and `DEDENT` come from the lexer.

```ebnf
program     = { statement } EOF ;
block       = ":" ( NEWLINE INDENT statement { statement } DEDENT
                  | simple_stmt ) ;

statement   = function_decl | when_stmt | while_stmt | repeat_stmt
            | for_stmt | simple_stmt ;
simple_stmt = ( let_stmt | return_stmt | "break" | "continue" | "pass"
              | import_stmt | assignment | expression ) NEWLINE ;

let_stmt    = ( "let" | "const" ) IDENT [ ":" TYPE ] "=" expression ;
assignment  = target ( "=" | "+=" | "-=" | "*=" | "/=" ) expression ;
target      = IDENT | postfix "[" expression "]" ;
function_decl = "function" IDENT "(" [ param { "," param } [ "," ] ] ")"
                [ "->" TYPE ] block ;
param       = IDENT [ ":" TYPE ] ;
return_stmt = "return" [ expression ] ;
when_stmt   = "when" expression block
              { "otherwise" "when" expression block }
              [ "otherwise" block ] ;
while_stmt  = "while" expression block ;
repeat_stmt = "repeat" expression block ;
for_stmt    = "for" IDENT "in" expression block ;
import_stmt = "import" IDENT [ "as" IDENT ] ;

expression  = or_expr ;
or_expr     = and_expr { "or" and_expr } ;
and_expr    = not_expr { "and" not_expr } ;
not_expr    = "not" not_expr | comparison ;
comparison  = additive [ comp_op additive ] ;      (* not chainable *)
comp_op     = "==" | "!=" | "<" | ">" | "<=" | ">=" | "in" | "not" "in" ;
additive    = term { ( "+" | "-" ) term } ;
term        = unary { ( "*" | "/" | "//" | "%" ) unary } ;
unary       = ( "-" | "+" ) unary | power ;
power       = postfix [ "**" unary ] ;             (* right-associative *)
postfix     = primary { "(" [ args ] ")" | "[" expression "]" | "." IDENT } ;
args        = expression { "," expression } [ "," ] ;
primary     = INT | FLOAT | STRING | "true" | "false" | "null" | IDENT
            | "(" expression ")"
            | "[" [ args ] "]"
            | "{" [ entry { "," entry } [ "," ] ] "}" ;
entry       = expression ":" expression ;
TYPE        = IDENT ;   (* must be one of the type names in section 4 *)
```

Precedence, lowest to highest: `or` → `and` → `not` → comparisons →
`+ -` → `* / // %` → unary `- +` → `**` → call / index / member.
So `-2 ** 2` is `-4`, and `a < b < c` is a syntax error (write `a < b and b < c`).

## 4. Types and values

NOVA is **dynamically and strongly typed**: values have types, variables do
not (unless annotated), and values are never silently converted.

| Type       | Values                                   |
|------------|------------------------------------------|
| `Int`      | whole numbers, arbitrary size            |
| `Float`    | 64-bit floating point                    |
| `String`   | immutable text                           |
| `Bool`     | `true`, `false`                          |
| `Null`     | `null`                                   |
| `List`     | ordered, mutable: `[1, "a", null]`       |
| `Map`      | insertion-ordered, mutable: `{"k": 1}`   |
| `Function` | user functions and builtins              |
| `Module`   | result of `import`                       |

Annotation-only names: `Number` (Int or Float) and `Any` (anything).

### Strong typing rules

- `+` works on two numbers, two Strings or two Lists. `"Age: " + 5` is a
  **type error**; write `"Age: " + to_text(5)`.
- Int and Float mix freely in arithmetic. Bool is **not** a number:
  `true + 1` is an error and `true == 1` is `false`.
- Conditions (`when`, `while`) and the operands of `and`, `or`, `not` must be
  Bool. `when 5:` is a type error.
- `<`, `>`, `<=`, `>=` compare two numbers or two Strings.
- `==` / `!=` work on any values; values of different types are unequal
  (except Int/Float: `2 == 2.0` is `true`). Lists and maps compare by content.

### Type annotations

`let x: Int = 5`, `function f(a: String) -> Bool:`. Annotations are
**checked at run time**: when the variable is declared, every time it is
reassigned, when a parameter receives an argument, and when a function
returns. An `Int` is accepted (and converted) where `Float` is declared.
`nova check` also reports annotations contradicted by a literal value
(`let n: Int = "x"`). This is **not** full static typing (that is planned for NOVA PRO).

## 5. Operators

| Operator | Meaning                                                             |
|----------|---------------------------------------------------------------------|
| `+`      | add numbers; concatenate Strings or Lists                           |
| `-` `*`  | subtract, multiply; `String * Int` / `List * Int` repeat            |
| `/`      | division, always a Float (`7 / 2` → `3.5`)                          |
| `//`     | floor division                                                      |
| `%`      | remainder                                                           |
| `**`     | power                                                               |
| `in`     | item in List, substring in String, key in Map; `not in` negates     |

Division or remainder by zero is a runtime error.

## 6. Variables and scope

- `let name = value` declares a variable; `const name = value` declares one
  that can't be reassigned. Every declaration needs a value.
- Declaring the same name twice in one scope is an error. An inner block may
  shadow an outer name.
- Assigning to a name that was never declared is an error (no implicit globals).
- **Block scoping**: every block (function body, loop body, `when` branch) has
  its own scope. Names declared inside are not visible outside.
- Compound assignment: `x += 1`, `x -= 1`, `x *= 2`, `x /= 2`, also on
  `items[i]` and `map[key]`.

## 7. Control flow

```nova
let score = 85
let n = 0

when score >= 90:
    show("A")
otherwise when score >= 80:
    show("B")
otherwise:
    show("C")

repeat 3:            # count must be an Int >= 0
    show("hi")

while n < 10:
    n += 1

for item in [1, 2, 3]:   # List items, String characters, or Map keys
    show(item)
```

`break` leaves the innermost loop, `continue` skips to its next iteration.
`pass` does nothing (useful for empty blocks). `for` iterates over a snapshot,
so changing the list inside the loop is safe.

## 8. Functions

```nova
function add(a, b):
    return a + b
```

- Calls must pass exactly as many arguments as there are parameters.
- A function without `return` (or with a bare `return`) returns `null`.
- Function declarations are **hoisted** within their block: a function can be
  called by code that appears before its declaration (in the same block) and
  functions can be mutually recursive.
- Function names are constant bindings.
- Functions are values: they can be passed, returned and stored. Inner
  functions are closures over the scope they were declared in.
- Maximum call depth is 1000 nested calls; exceeding it is a "Stack overflow"
  runtime error with a stack trace.

## 9. Lists and maps

- Index with `[i]`. Negative indexes count from the end (`xs[-1]`). Out-of-range
  indexes are errors.
- Strings can be indexed (`"abc"[0]` → `"a"`) but not modified.
- Map keys must be String or Int. Reading a missing key is an error with a
  suggestion; test with `has_key(m, k)` or `k in m` first.

## 10. Modules

`import name` / `import name as alias` binds a module object; members are read
with `name.member`. Resolution order:

1. native standard-library modules: `math`, `strings`, `lists`, `filesystem`, `json`, `time`
2. standard-library modules written in NOVA: `collections`
3. `name.nova` in the same folder as the importing file

A module's top-level declarations are its members. A module runs once, the
first time it is imported. Circular imports are an error. Modules are constant
bindings. `.` is only valid on modules (use `map["key"]` for maps).

## 11. Errors

Every error has a kind, message, file, line, column and often a hint:

| Kind            | When                                                    |
|-----------------|---------------------------------------------------------|
| Lexical error   | bad characters, unterminated strings, tabs, brackets    |
| Syntax error    | the token sequence doesn't match the grammar            |
| Error           | semantic problems found before running (undefined names, misplaced `return`, ...) |
| Type error      | operation on the wrong types, wrong argument count, annotation mismatch |
| Runtime error   | division by zero, missing key, index out of range, stack overflow |
| Import error    | unknown module or member, circular import               |

`nova run` analyzes the whole program first; if there are errors it reports
all of them and runs nothing. Runtime errors include a NOVA stack trace.
A Python traceback is never part of normal output.

## 12. Execution order

`nova run file.nova`: lex → parse → semantic analysis (all errors reported) →
interpret. Within a block: function declarations are bound first, then
statements run top to bottom.

## Planned (not implemented)

Static type checking, generics, interfaces/traits, enums, pattern matching,
null safety, error handling inside NOVA (`try`/`catch`), string interpolation,
classes/records, async/await, bytecode VM, native compiler, package manager.
See `DEVELOPMENT_STATUS.md` for the roadmap.
