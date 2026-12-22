# AGENTS.md

## What this is

airddr turns a webcam into a dance pad: it tracks your feet with MediaPipe pose landmarks, lets you calibrate four floor zones by stepping on them, and holds the matching arrow key down while a foot is in a zone. It is for playing StepMania-style rhythm games on a bare floor without a pad. It is built with Python 3.11, uv, MediaPipe, OpenCV and pynput, and runs on macOS.

## Commands

```sh
make setup   # install what the project needs
make run     # run it
make test    # run the tests
make lint    # check style
```

## Code

- Write the simplest thing that works. Complexity is the enemy.
- No abstraction until the third time you need it.
- Small functions that do one thing.
- Functions and plain data before classes. Composition before inheritance.
- Pass dependencies in. No globals.
- Names say what the thing is. No abbreviations.
- Use types wherever the language has them.
- Comments say why, never what.
- Delete dead code. Never comment it out.
- Avoid dependencies. Use what the language ships with first.
- Ask before adding one, and say what it is needed for.
- Test behaviour, not internals. A bug fix comes with a test that fails without it.

## Working with me

- If something is broken, surprising or unclear, stop and tell me. We fix it together.
- No workarounds. No fallbacks, shims or retries that hide a failure.
- Do what was asked. Suggest the rest, don't build it.
- Keep answers short: what changed, what is left.
- A change is done when `make test` and `make lint` pass. If you could not run them, say so.

## Git

- [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/): `type(scope): subject`.
- Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`. Scope is optional.
- Subject is lowercase and imperative: `fix(auth): reject expired tokens`.
- One change per commit. Commit straight to `main` once it is verified.
- Never push.

## Docs

- The only docs in the root are `README.md`, `AGENTS.md` and `CLAUDE.md`. Every other doc goes in `docs/`.
- `README.md`: a tagline, one sentence on what it is, then sections.
- Each section is a code block with at most one or two short sentences.
- Section headings are one word: Setup, Usage, Features, Customize, Contributing.
- Write plainly and modestly. Describe what it does. No selling, no slogans.
- `docs/PROGRESS.md` is the state between sessions. Read it before starting. Run `/checkpoint` before stopping.
