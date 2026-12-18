<!--
NOVA: The Language Book. Built into a PDF by book/build.py.
Every ```nova block is executed during the build and its real output inserted.
Keep code lines at 60 characters or less.
-->

# Meet NOVA

NOVA is a general-purpose programming language built around one idea: code should be easy to read, and when something goes wrong, the language should tell you what happened in plain words. This book teaches you NOVA from your very first line of code to the internals of the interpreter that runs it.

Here is a complete NOVA program:

```nova
let name = "NOVA"

function greet(person):
    show("Welcome to " + person)

greet(name)
```

Even if you have never programmed before, you can probably guess what it does. That is the point.

## What makes NOVA different

- **It reads like English.** Conditions start with `when` and `otherwise`. You print with `show` and read input with `ask`. A loop that runs five times is written `repeat 5:`.
- **It checks before it runs.** Before running a single line, NOVA reads your whole program and reports every misspelled name, misplaced `return` and wrong number of arguments at once.
- **It never guesses.** NOVA is *strongly typed*: it will not silently turn a number into text or text into a number. `"Age: " + 20` is an error that tells you exactly how to fix it.
- **Its errors teach.** Every error has a plain message, a hint, the file, line and column, and a little arrow pointing at the problem.

## Two ways to use NOVA

NOVA is designed to grow with you. **NOVA Simple** is the language you will learn first: no boilerplate, no type declarations required, friendly errors. **NOVA PRO** is the long-term plan for larger software: optional static types, generics, pattern matching and concurrency. Both are the same language; PRO features are additions, not a different dialect.

> Note: This book is honest about status. Everything taught in chapters 1 to 15 works today and every example was run while the book was built. Planned features are clearly marked as planned and collected in chapter 17.

## How this book is organised

Chapters 2 to 13 teach the language step by step. Chapter 14 shows how to read errors, chapter 15 covers the formatter, and chapter 16 builds four small projects. Chapter 17 opens the hood and shows how NOVA turns text into a running program. The appendices are a reference you can come back to.

Code you type looks like this, with a NOVA label:

```nova
show("I am code")
```

and the output NOVA printed sits right below it, labelled OUTPUT. Commands typed into a terminal are shown on a dark background.

# Installing and Running NOVA

NOVA needs Python 3.10 or newer and nothing else. The interpreter is written in Python today; a faster virtual machine is on the roadmap.

## Getting NOVA

Download or clone the repository from GitHub (github.com/urstrulyrammukesh/nova). Inside it you will find the `nova` launcher in the `bin` folder. On macOS and Linux:

```text
cd nova
./bin/nova version
```

On Windows use `bin\nova.cmd version`. To type just `nova` from any folder, add the `bin` folder to your PATH. The rest of this book assumes you did.

```terminal
$ nova version
```

## Running a program

Save the program from chapter 1 as `hello.nova` and run it:

```terminal
$ nova run hello.nova
```

The first line is your program's output. The second line comes from NOVA itself, to confirm everything worked. Add `--quiet` if you don't want it.

## Checking without running

`nova check` reads and analyses a program without running it. It is handy in an editor or before running a program that changes files.

```terminal
$ nova check hello.nova
```

## The interactive shell

`nova repl` starts an interactive shell where every line runs as soon as you press Enter. Type an expression and NOVA shows its value. Blocks (lines ending in `:`) continue until you enter an empty line.

```repl
nova> show("Hello NOVA")
nova> 6 * 7
nova> let city = "Pune"
nova> city
```

Type `exit` to leave.

## NOVA in Visual Studio Code

The repository contains a VS Code extension in `editor/vscode-extension`. Open the NOVA folder in VS Code and press F5 ("Try the NOVA extension") to start a VS Code window with it loaded. You get syntax colouring, snippets, completion, red underlines for errors when you save, Format Document, and a play button that runs the current file in the integrated terminal.

> Tip: In VS Code, set `"editor.formatOnSave": true` so every file is neatly formatted when you save it.

# Your First Programs

## Showing things

`show` prints its values on one line, separated by spaces, and then moves to the next line:

```nova
show("Hello, World!")
show("2 + 3 is", 2 + 3)
show()
show("an empty show() prints a blank line")
```

## Comments

Everything after a `#` is a comment. NOVA ignores comments; they are notes for people.

```nova
# This line is a comment
show("Comments are ignored")  # so is this part
```

## Asking the user

`ask` prints a prompt, waits for the user to type a line and returns what they typed as text. In this book, what the user typed appears right after the prompt.

```nova input=Ada
let name = ask("What is your name? ")
show("Nice to meet you, " + name + "!")
```

## One statement per line

Each line holds one statement. Blocks, such as the body of a function, are indented with spaces under a line that ends in `:`. Four spaces per level is the standard.

```nova
let hour = 9
when hour < 12:
    show("Good morning")
    show("Have a great day")
show("This line is outside the block")
```

> Warning: Indent with spaces, never tabs. NOVA rejects tabs in indentation, so code always looks the same in every editor.

# Values and Types

Every value in NOVA has a type. You can ask for it with `type_of`:

```nova
show(type_of(42))
show(type_of(3.14))
show(type_of("text"))
show(type_of(true))
show(type_of(null))
show(type_of([1, 2]))
show(type_of({"a": 1}))
show(type_of(show))
```

## Numbers

`Int` holds whole numbers of any size; `Float` holds numbers with a decimal point. Long numbers can use underscores to stay readable.

```nova
let population = 1_400_000_000
let pi = 3.14159
show(population, pi)
show(2 ** 100)
show(1.5e3)
```

## Text

A `String` is text in double or single quotes. Special characters use escapes: `\n` is a new line, `\t` a tab, `\"` a double quote.

```nova
show("Line one\nLine two")
show('She said "hi"')
show("It\'s fine")
```

## Booleans and null

`Bool` has two values, `true` and `false`. `null` means "no value". A function that doesn't return anything returns `null`.

## Strong typing

NOVA never converts values behind your back. Adding text and a number is a mistake, and NOVA says so:

```nova error
let age = 20
show("Age: " + age)
```

Convert explicitly with `to_text`, `to_int` or `to_float`:

```nova
let age = 20
show("Age: " + to_text(age))
show(to_int("42") + 1)
show(to_float("2.5") * 2)
```

Int and Float mix freely in arithmetic. `Bool` is not a number, so `true + 1` is an error and `true == 1` is simply `false`.

```nova
show(1 + 0.5)
show(2 == 2.0)
show(true == 1)
```

# Variables and Constants

## let and const

A variable is a name for a value. Create one with `let`; change it later with `=`. A `const` can never change.

```nova
let score = 10
score = score + 5
score += 1
show(score)

const language = "NOVA"
show(language)
```

Changing a constant is caught before the program runs:

```nova error
const speed_of_light = 299792458
speed_of_light = 3
```

## Declare before you use

Every variable must be declared with `let` or `const` before it is used or assigned. This catches typos that would otherwise create a brand-new variable by accident:

```nova error
let total = 0
totl = 5
```

## Scope

Every block has its own scope. A variable declared inside a block exists only inside it. A block can still read and change variables from outside.

```nova
let message = "outside"
let count = 0
when true:
    let message = "inside"
    count += 1
    show(message)
show(message, count)
```

## Type annotations

You can state what type a variable must hold. NOVA checks it when the variable is created and every time it changes. An `Int` is accepted where a `Float` is declared.

```nova
let price: Float = 99
let item: String = "book"
show(price, item)
```

```nova error
let count: Int = 1
count = to_text(5)
```

> Note: Annotations are checked while the program runs (and obvious mismatches by `nova check`). Full static typing, where every type is checked before running, is planned for NOVA PRO.

Available type names: `Int`, `Float`, `Number` (Int or Float), `String`, `Bool`, `Null`, `List`, `Map`, `Function`, `Module`, `Any`.

# Operators and Expressions

## Arithmetic

| Operator | Meaning | Example | Result |
|---|---|---|---|
| `+` | add | `7 + 2` | `9` |
| `-` | subtract | `7 - 2` | `5` |
| `*` | multiply | `7 * 2` | `14` |
| `/` | divide (always Float) | `7 / 2` | `3.5` |
| `//` | floor division | `7 // 2` | `3` |
| `%` | remainder | `7 % 2` | `1` |
| `**` | power | `7 ** 2` | `49` |

```nova
show(7 + 2, 7 - 2, 7 * 2, 7 / 2, 7 // 2, 7 % 2, 7 ** 2)
show("ab" + "cd", "ha" * 3, [1, 2] + [3])
```

Dividing by zero stops the program with a clear error:

```nova error
let people = 0
show(100 / people)
```

## Comparison

`==`, `!=`, `<`, `>`, `<=` and `>=` produce a Bool. Ordering works between two numbers or two Strings. `in` tests membership.

```nova
show(3 > 2, 3 == 3.0, "apple" < "banana")
show("cat" in "concatenate", 2 in [1, 2, 3])
show("x" not in "abc")
```

Comparisons cannot be chained; join them with `and`:

```nova
let x = 5
show(1 < x and x < 10)
```

## Logic

`and`, `or` and `not` work on Bools only. `and` and `or` stop early: if the left side decides the answer, the right side is never evaluated.

```nova
let tickets = 0
show(tickets > 0 and 100 / tickets > 5)
show(not false)
```

## Precedence

From lowest to highest: `or`, `and`, `not`, comparisons, `+ -`, `* / // %`, unary minus, `**`, then calls and indexing. Use parentheses when in doubt.

```nova
show(2 + 3 * 4)
show((2 + 3) * 4)
show(-2 ** 2)
```

# Making Decisions

## when and otherwise

`when` runs its block if the condition is true. `otherwise when` adds more conditions, checked in order; `otherwise` catches everything else.

```nova
let temperature = 24
when temperature > 30:
    show("Hot")
otherwise when temperature > 15:
    show("Pleasant")
otherwise:
    show("Cold")
```

## Conditions must be true or false

Some languages treat `0` or empty text as false. NOVA does not: a condition must be a Bool. This avoids a whole family of subtle bugs.

```nova error
let items = 3
when items:
    show("we have items")
```

```nova
let items = 3
when items > 0:
    show("we have items")
```

## Short blocks

A block with a single simple statement may sit on the same line. `nova format` will expand it, but it is handy when typing in the shell.

```nova
let ready = true
when ready: show("Go!")
```

# Loops

## repeat

`repeat` runs a block a fixed number of times:

```nova
repeat 3:
    show("NOVA")
```

## while

`while` repeats as long as its condition is true:

```nova
let countdown = 3
while countdown > 0:
    show(countdown)
    countdown -= 1
show("Lift off!")
```

## for

`for` visits every item of a list, every character of a String, or every key of a map. `range` makes lists of numbers.

```nova
for fruit in ["apple", "mango", "kiwi"]:
    show("I like", fruit)

for letter in "abc":
    show(letter)

show(range(5))
show(range(2, 6))
show(range(10, 0, -3))
```

## break and continue

`break` leaves the loop; `continue` jumps to the next round.

```nova
for n in range(1, 10):
    when n % 2 == 0:
        continue
    when n > 7:
        break
    show(n)
```

> Tip: Changing a list while a `for` loop walks over it is safe in NOVA: the loop works on a snapshot taken when it started.

# Functions

## Defining and calling

A function is a named, reusable block of code. Values go in through *parameters*; a result comes out with `return`.

```nova
function area(width, height):
    return width * height

show(area(3, 4))
show(area(10, 2.5))
```

A function without `return` gives back `null`. NOVA checks that every call passes the right number of arguments:

```nova error
function area(width, height):
    return width * height

show(area(3))
```

## Annotated functions

Parameters and results can carry type annotations, checked at every call:

```nova
function initials(first: String, last: String) -> String:
    return first[0] + last[0]

show(initials("Ram", "Yadav"))
```

## Recursion

A function may call itself. Each call needs a smaller problem and a *base case* that stops:

```nova
function factorial(n: Int) -> Int:
    when n <= 1:
        return 1
    return n * factorial(n - 1)

show(factorial(10))
show(factorial(25))
```

Forget the base case and NOVA stops after 1000 nested calls with a stack trace instead of crashing:

```nova error
function forever(n):
    return forever(n + 1)

forever(0)
```

## Order doesn't matter

Functions are available in their whole block, even above their definition. That makes mutual recursion natural:

```nova
show(is_even(10))

function is_even(n):
    when n == 0:
        return true
    return is_odd(n - 1)

function is_odd(n):
    when n == 0:
        return false
    return is_even(n - 1)
```

## Functions are values

Functions can be stored in variables, passed to other functions and returned from them.

```nova
function twice(action, value):
    return action(action(value))

function add_ten(x):
    return x + 10

show(twice(add_ten, 1))
```

A function defined inside another function remembers the variables around it. This is called a *closure*:

```nova
function make_counter():
    let count = 0
    function next():
        count += 1
        return count
    return next

let counter = make_counter()
counter()
counter()
show(counter())
```

# Lists

A list is an ordered collection. Items can be of any type.

```nova
let scores = [88, 92, 79]
show(scores)
show(scores[0], scores[-1])
show(length(scores))
```

Positions start at 0. Negative positions count from the end. Reading past the end is an error with a hint:

```nova error
let scores = [88, 92, 79]
show(scores[3])
```

## Changing lists

```nova
let tasks = ["wake up"]
append(tasks, "code")
append(tasks, "sleep")
tasks[0] = "wake up early"
show(tasks)
```

## The lists module

`import lists` adds more tools. `sort` and `reverse` return new lists; `append`, `remove`, `insert` and `pop` change the list in place.

```nova
import lists

let numbers = [5, 3, 9, 1]
show(lists.sort(numbers))
show(lists.reverse(numbers))
show(lists.contains(numbers, 9), lists.index_of(numbers, 3))
lists.remove(numbers, 9)
show(numbers)
```

## Working through a list

```nova
let prices = [120, 45, 300, 80]
let total = 0
let expensive = []
for p in prices:
    total += p
    when p > 100:
        append(expensive, p)
show("Total:", total)
show("Over 100:", expensive)
```

# Maps

A map connects keys to values, like a dictionary connects words to meanings. Keys are Strings or Ints.

```nova
let student = {
    "name": "Alex",
    "age": 20,
    "grades": [88, 92, 79],
}
show(student["name"])
student["age"] += 1
student["city"] = "Delhi"
show(student)
show(length(student))
```

## Keys, values and checks

```nova
let stock = {"apples": 4, "pears": 0}
show(keys(stock))
show(values(stock))
show(has_key(stock, "kiwis"), "apples" in stock)

for fruit in keys(stock):
    show(fruit, "->", stock[fruit])
```

Reading a key that doesn't exist is an error, and NOVA suggests the key you probably meant:

```nova error
let user = {"name": "Ada", "email": "ada@example.com"}
show(user["emial"])
```

## Lists of maps

Lists of maps are how NOVA programs usually hold records:

```nova
let people = [
    {"name": "Ada", "age": 36},
    {"name": "Linus", "age": 28},
]
for person in people:
    show(person["name"], "is", person["age"])
```

# Modules and the Standard Library

## Importing

Larger tools live in modules. `import` makes a module available; its members are reached with a dot. `as` gives a shorter name.

```nova
import math
import strings as s

show(math.sqrt(16), math.pi)
show(s.uppercase("nova"))
```

A typo in a module or member name is caught before running:

```nova error
import maths
```

## A tour of the standard library

| Module | Highlights |
|---|---|
| `math` | `sqrt`, `power`, `abs`, `round`, `floor`, `ceil`, `min`, `max`, `random`, `random_int`, `pi` |
| `strings` | `uppercase`, `lowercase`, `trim`, `split`, `join`, `replace`, `contains`, `find` |
| `lists` | `sort`, `reverse`, `remove`, `insert`, `pop`, `contains`, `index_of`, `copy` |
| `collections` | `sum`, `average`, `map_list`, `filter_list`, `reduce`, `unique`, `flatten` |
| `json` | `parse_json`, `encode_json` |
| `time` | `current_time`, `date`, `timestamp`, `sleep` |
| `filesystem` | `read_file`, `write_file`, `append_file`, `exists`, `list_directory` |

```nova
import math
import strings

show(math.round(2.5), math.round(3.14159, 2))
show(math.max([4, 9, 2]))
show(strings.split("red,green,blue", ","))
show(strings.join(["a", "b", "c"], "-"))
show(strings.replace("hello", "l", "L"))
```

## A module written in NOVA

`collections` is itself written in NOVA. It takes functions as arguments:

```nova
import collections

function square(x):
    return x * x

function is_big(x):
    return x > 10

let numbers = [2, 3, 4, 5]
let squares = collections.map_list(numbers, square)
show(squares)
show(collections.filter_list(squares, is_big))
show(collections.sum(numbers), collections.average(numbers))
```

## Your own modules

Any file `shapes.nova` in the same folder as your program can be imported with `import shapes`. Its top-level functions, variables and constants become its members. A module runs once, the first time it is imported, and two modules importing each other is reported as an error.

```nova norun
# shapes.nova
const unit = "cm"

function square_area(side):
    return side * side
```

```nova norun
# main.nova
import shapes
show(shapes.square_area(4), shapes.unit)
```

# Files, JSON and Time

## Files

The `filesystem` module reads and writes real files. Because it touches your disk, it only exists in programs that ask for it with `import filesystem`, which makes such programs easy to spot.

```nova
import filesystem as fs

fs.write_file("notes.txt", "first line\n")
fs.append_file("notes.txt", "second line\n")
show(fs.exists("notes.txt"))
show(fs.read_file("notes.txt"))
```

> Warning: `write_file` replaces a file's contents without asking. There is no sandbox yet: a NOVA program has the same file permissions as the person running it. Only run programs you trust.

## JSON

JSON is the most common way programs exchange data. `parse_json` turns JSON text into NOVA maps and lists; `encode_json` goes the other way.

```nova
import json

let text = "{\"title\": \"Dune\", \"year\": 1965}"
let book = json.parse_json(text)
show(book["title"], book["year"])
book["read"] = true
show(json.encode_json(book))
```

## Time

```nova norun
import time

show("Today is", time.date())
show("The time is", time.current_time())
time.sleep(1)
show("One second later")
```

That example is not run in the book because its output changes every time.

# When Things Go Wrong

Errors are not failures; they are NOVA explaining something. Learning to read them is the fastest way to get better.

## Anatomy of an error

```nova error
let username = "ada"
show(usernme)
```

- The **first line** says what kind of problem it is and what happened.
- The **second line**, when present, is a hint: here, the name you probably meant.
- **File, Line and Column** say where. The source line is repeated with an arrow under the exact spot.

## Kinds of errors

| Kind | Meaning |
|---|---|
| Lexical error | a character or string NOVA cannot read |
| Syntax error | the words are not in a valid order |
| Error | found while checking: undefined names, misplaced `return` |
| Type error | the wrong type of value, or wrong argument count |
| Runtime error | went wrong while running: division by zero, missing key |
| Import error | a module or member that doesn't exist |

## NOVA knows other languages

If you come from another language, NOVA recognises common habits and points you to the NOVA way:

```nova error
if 3 > 2:
    show("yes")
```

```nova error
print("hello")
```

```nova error
let ready = true
show(ready && true)
```

## Every problem at once

`nova check` and `nova run` report every problem the checker finds, not just the first, so you can fix them in one go:

```nova error
show(first)
show(second)
return 1
```

## Stack traces

When an error happens inside a function, NOVA lists the calls that led there, oldest first:

```nova error
function divide(a, b):
    return a / b

function average(total, count):
    return divide(total, count)

show(average(10, 0))
```

# Clean Code with nova format

`nova format` rewrites programs in one standard style: four-space indentation, single spaces around operators, one statement per line, tidy lists and maps. When everyone's code looks the same, everyone can read everyone's code.

## Before and after

Suppose `messy.nova` contains this (it runs, but it is hard to read):

```nova
let   x=1+2*3   # trailing comment
function   add(a,b) :
  return (a+b)*2
when x>3 : show( add(x, 1) )
```

```terminal
$ printf 'let   x=1+2*3   # trailing comment\nfunction   add(a,b) :\n  return (a+b)*2\nwhen x>3 : show( add(x, 1) )\n' > messy.nova
$ nova format messy.nova
$ cat messy.nova
```

## Using it

```text
nova format main.nova      format one file
nova format .              every .nova file in a folder
nova format --check .      only report; exit code 1 if
                           anything needs formatting
nova format -              read stdin, write stdout
```

## What the formatter promises

- **Comments are never lost.** Own-line comments stay on their own line; end-of-line comments stay at the end of their line.
- **Your literals stay as written:** `1_000`, single quotes and escapes are untouched. Parentheses you wrote are kept.
- **Meaning never changes.** After formatting, NOVA parses the result again and compares it with the original program. If anything differs, it refuses to write the file.

> Note: The formatter does not wrap long lines yet.

# Projects

Time to put everything together. Each project is complete and runs as shown.

## Project 1: Grade book

```nova
function average(numbers):
    let total = 0
    for n in numbers:
        total += n
    return total / length(numbers)

function letter(score):
    when score >= 90:
        return "A"
    otherwise when score >= 80:
        return "B"
    otherwise when score >= 70:
        return "C"
    return "F"

let classroom = {
    "Asha": [95, 88, 92],
    "Ravi": [72, 81, 77],
    "Meera": [64, 70, 68],
}

for name in keys(classroom):
    let avg = average(classroom[name])
    show(name, "averages", avg, "->", letter(avg))
```

## Project 2: Word counter

```nova
import strings
import lists

let text = "the cat saw the dog and the dog saw a cat"
let counts = {}
for word in strings.split(text):
    when has_key(counts, word):
        counts[word] += 1
    otherwise:
        counts[word] = 1

for word in lists.sort(keys(counts)):
    when counts[word] > 1:
        show(word, "appears", counts[word], "times")
show(length(counts), "different words")
```

## Project 3: A to-do list that remembers

This program keeps its tasks in a JSON file, so they survive between runs.

```nova
import filesystem as fs
import json

const SAVE_FILE = "todo.json"

function load():
    when fs.exists(SAVE_FILE):
        return json.parse_json(fs.read_file(SAVE_FILE))
    return []

function save(tasks):
    fs.write_file(SAVE_FILE, json.encode_json(tasks, 2))

let tasks = load()
append(tasks, {"title": "Learn NOVA", "done": true})
append(tasks, {"title": "Build a project", "done": false})
save(tasks)

for task in load():
    let mark = "[ ]"
    when task["done"]:
        mark = "[x]"
    show(mark, task["title"])
```

## Project 4: Guess the number

The secret is fixed here so the book's output is always the same. For a real game use `math.random_int(1, 100)`.

```nova input=50;25;37
let secret = 37
let tries = 0
let found = false
while not found:
    let guess = to_int(ask("Your guess: "))
    tries += 1
    when guess < secret:
        show("Higher!")
    otherwise when guess > secret:
        show("Lower!")
    otherwise:
        found = true
show("Got it in", tries, "tries.")
```

> Try it: Extend the grade book to print the best student, or let the to-do list mark a task as done by its number.

# How NOVA Works Inside

This chapter is for the curious. You don't need it to write NOVA, but it shows how a programming language is built, and every stage named here is a real file in the NOVA repository.

## The pipeline

A NOVA program goes through five stages:

1. **Lexer** (`lexer.py`) reads characters and produces *tokens*: keywords, names, numbers, operators. It also turns indentation into INDENT and DEDENT tokens.
2. **Parser** (`parser.py`) reads tokens and builds an *abstract syntax tree* (AST), a tree of nodes like "a call to show with one argument".
3. **Semantic analyser** (`semantic.py`) walks the tree before anything runs, tracking scopes to find undefined names, bad assignments, wrong argument counts and misplaced statements.
4. **Interpreter** (`interpreter.py`) walks the tree again and does what each node says.
5. **Runtime** (`runtime.py`, `builtins.py`, `stdlib/`) provides values, `show`, `ask` and the modules.

## Seeing tokens

`nova tokens` prints what the lexer produced: the position, the token type and its value.

```terminal
$ printf 'let total = 2 + 3\nshow(total)\n' > tiny.nova
$ nova tokens tiny.nova
```

## Seeing the tree

`nova ast` prints the syntax tree as JSON. For `show(1 + 2)`:

```terminal
$ printf 'show(1 + 2)\n' > one.nova
$ nova ast one.nova
```

Notice how the tree already encodes precedence: `1 + 2` sits inside the call as one `Binary` node.

## The parser

NOVA uses a *recursive-descent* parser: one function per grammar rule, each calling the rules below it. Operator precedence falls out of the call order: `parse_or` calls `parse_and`, which calls `parse_not`, and so on down to `parse_primary`. The full grammar is in Appendix B.

## Scopes at run time

Each block creates an *environment*: a table of names with a link to the enclosing one. Looking up a name walks outward until it is found. A function value keeps a reference to the environment where it was defined, which is exactly what makes closures work.

## Errors without Python tracebacks

Every error a user can trigger is a `NovaError` carrying a kind, message, location and hint. Built-in functions raise errors without a location, and the interpreter attaches the location of the call. That is how a mistake inside `math.sqrt` points at your line, not at Python code.

## Speed

Today NOVA is a tree-walking interpreter running on top of Python, so it is slower than Python itself: about 11 times slower on the repository's benchmarks (`benchmarks/run.py`). That is expected for this design. The next performance milestone is a bytecode compiler and a stack-based virtual machine, measured against the same benchmarks.

# The Road Ahead

NOVA is young. This is the plan, in order. None of it is available yet.

## Next

- Error handling inside NOVA programs (catching errors).
- String interpolation, such as `"Hello {name}"`.
- Records: named groups of fields.
- Long-line wrapping in the formatter.

## NOVA PRO

- Static type checking with type inference.
- Generics, interfaces, enums and pattern matching.
- Null safety.
- Concurrency with a defined, safe execution model.

## Performance

- A bytecode instruction set, a compiler from the existing AST and a stack-based virtual machine, with the whole test suite run against both the interpreter and the VM so they behave identically.
- Later: an intermediate representation and an investigation of native compilation (for example through LLVM), only once the language specification is stable.

## Ecosystem

- A package manager (`nova install`), with manifests, lockfiles and integrity checks. No package registry exists yet.
- A permission system for files and packages.
- A language server for richer editor support.

> Note: Progress is tracked in `DEVELOPMENT_STATUS.md` in the repository, which always says what is implemented, experimental or planned.

# Appendix A: Keywords

| Keyword | Purpose |
|---|---|
| `let` | declare a variable |
| `const` | declare a constant |
| `function` | declare a function |
| `return` | leave a function with a value |
| `when` | run a block if a condition is true |
| `otherwise` | the alternative branch of `when` |
| `while` | loop while a condition is true |
| `repeat` | loop a fixed number of times |
| `for`, `in` | loop over items; `in` also tests membership |
| `break` | leave the current loop |
| `continue` | skip to the next round of the loop |
| `pass` | do nothing (an empty block) |
| `import`, `as` | use a module, optionally renamed |
| `true`, `false` | the Bool values |
| `null` | no value |
| `and`, `or`, `not` | logic |

# Appendix B: Grammar

The complete grammar of NOVA, in EBNF. `NEWLINE`, `INDENT` and `DEDENT` are produced by the lexer.

```text
program     = { statement } EOF ;
block       = ":" ( NEWLINE INDENT statement
                    { statement } DEDENT
                  | simple_stmt ) ;
statement   = function_decl | when_stmt | while_stmt
            | repeat_stmt | for_stmt | simple_stmt ;
simple_stmt = ( let_stmt | return_stmt | "break"
              | "continue" | "pass" | import_stmt
              | assignment | expression ) NEWLINE ;
let_stmt    = ( "let" | "const" ) IDENT [ ":" TYPE ]
              "=" expression ;
assignment  = target ( "=" | "+=" | "-=" | "*=" | "/=" )
              expression ;
target      = IDENT | postfix "[" expression "]" ;
function_decl = "function" IDENT "(" [ params ] ")"
                [ "->" TYPE ] block ;
params      = param { "," param } [ "," ] ;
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
comparison  = additive [ comp_op additive ] ;
comp_op     = "==" | "!=" | "<" | ">" | "<=" | ">="
            | "in" | "not" "in" ;
additive    = term { ( "+" | "-" ) term } ;
term        = unary { ( "*" | "/" | "//" | "%" ) unary } ;
unary       = ( "-" | "+" ) unary | power ;
power       = postfix [ "**" unary ] ;
postfix     = primary { "(" [ args ] ")"
                      | "[" expression "]"
                      | "." IDENT } ;
args        = expression { "," expression } [ "," ] ;
primary     = INT | FLOAT | STRING | "true" | "false"
            | "null" | IDENT | "(" expression ")"
            | "[" [ args ] "]"
            | "{" [ entry { "," entry } [ "," ] ] "}" ;
entry       = expression ":" expression ;
```

# Appendix C: Built-in Functions

These are available in every program without an import.

| Function | Description |
|---|---|
| `show(values...)` | print values separated by spaces |
| `ask(prompt)` | read a line of text; `null` at end of input |
| `length(x)` | items in a String, List or Map |
| `type_of(x)` | the name of a value's type |
| `to_text(x)` | convert any value to a String |
| `to_int(x)` | convert a Float, String or Bool to an Int |
| `to_float(x)` | convert an Int or String to a Float |
| `range(...)` | `range(end)`, `range(start, end)` or `range(start, end, step)` |
| `append(list, x)` | add an item to the end of a list |
| `keys(map)` | list of a map's keys |
| `values(map)` | list of a map's values |
| `has_key(map, k)` | `true` if the key exists |
| `assert(cond, msg)` | stop with an error if the condition is false |

The full module reference is in `docs/standard-library.md` in the repository.

# Appendix D: Command Line

```terminal
$ nova help
```
