# Learn NOVA

Every snippet in this guide runs with `nova run` as written.

## 1. What is NOVA?

NOVA is a general-purpose language designed to read like plain English while
catching mistakes early: it checks your whole program before running it and
explains errors in everyday words. Today NOVA runs on a tree-walking
interpreter written in Python.

## 2. Hello, World

Save as `hello.nova` and run `nova run hello.nova`:

```nova
show("Hello, World!")
```

## 3. Variables

```nova
let age = 20          # can change
const language = "NOVA"   # cannot change
age = age + 1
show(language, age)
```

## 4. Data types

```nova
let count = 3                 # Int
let price = 9.99              # Float
let name = "Ada"              # String
let ready = true              # Bool
let nothing = null            # Null
show(type_of(count), type_of(price), type_of(name), type_of(ready), type_of(nothing))
```

NOVA never converts types behind your back:

```nova
let age = 20
show("Age: " + to_text(age))   # "Age: " + age would be a type error
```

## 5. Operators

```nova
show(7 + 2, 7 - 2, 7 * 2, 7 / 2, 7 // 2, 7 % 2, 7 ** 2)
show(3 > 2 and 2 > 1, not true, "a" in "cat")
```

## 6. Conditions

```nova
let temperature = 25
when temperature > 30:
    show("Hot")
otherwise when temperature > 15:
    show("Pleasant")
otherwise:
    show("Cold")
```

## 7. Loops

```nova
repeat 3:
    show("NOVA")

let n = 1
while n <= 3:
    show(n)
    n += 1

for fruit in ["apple", "pear"]:
    show(fruit)

for i in range(5):
    when i == 3: break
    show(i)
```

## 8. Functions

```nova
function area(width, height):
    return width * height

show(area(3, 4))

function factorial(n: Int) -> Int:
    when n <= 1: return 1
    return n * factorial(n - 1)

show(factorial(5))
```

## 9. Lists and maps

```nova
let numbers = [10, 20, 30]
append(numbers, 40)
show(numbers[0], numbers[-1], length(numbers))

let student = {"name": "Alex", "age": 20}
student["age"] += 1
show(student["name"], student["age"])
for key in keys(student):
    show(key, student[key])
```

## 10. Modules

```nova
import math
import strings

show(math.sqrt(16), strings.uppercase("nova"))
```

Your own file `shapes.nova` next to your program is imported with `import shapes`.

## 11. Reading errors

```nova error
let username = "ada"
show(usernme)
```

```
Error: Undefined variable 'usernme'
Did you mean 'username'?
File: main.nova
Line: 2
Column: 6

  2 | show(usernme)
           ^
```

The first line says what went wrong, the second how to fix it, then where.
`nova check file.nova` finds these problems without running anything.

## 12. The interactive shell

```
$ nova repl
NOVA Interactive Shell (v0.1.0)
Type 'exit' to quit. Blocks end with an empty line.
nova> 6 * 7
42
```

More examples are in the `examples/` folder.
