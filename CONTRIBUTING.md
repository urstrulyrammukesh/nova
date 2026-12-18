# Contributing to NOVA

1. Run the tests before and after every change: `python3 -m unittest discover -s tests`.
2. Every new feature needs tests; every fixed bug needs a regression test.
3. Keep stages separate: lexer → parser → semantic → interpreter. Code in one
   stage should not reach into another's internals.
4. Update `docs/language-reference.md` when behavior changes, and
   `CHANGELOG.md` / `DEVELOPMENT_STATUS.md` when a feature lands.
5. Errors users can trigger must be `NovaError` subclasses with a location and,
   where possible, a hint. Never let a Python exception reach the user.
6. No third-party runtime dependencies without discussion.
7. Document a feature as available only once it works and is tested.
