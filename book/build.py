"""Build "NOVA: The Language Book" (book/nova-book.md -> book/NOVA-Book.pdf).

A small, dependency-free typesetter. It understands a Markdown subset and
writes a PDF using the standard PDF fonts (Helvetica, Courier), so nothing has
to be installed or embedded.

Every example is executed while building, so the book always shows the real
output of the current interpreter:

  ```nova              run the code, print it and its output
  ```nova input=A;B    same, feeding the lines A and B to ask()
  ```nova error        run the code; it must fail; show the real error message
  ```nova norun        show only (still parsed, so it must be valid NOVA)
  ```terminal          lines starting with "$ " are run in a shell (with `nova`
                       on PATH, in a scratch copy of examples/); output is inserted
  ```repl              lines starting with "nova> " (and "...   ") are fed to the
                       REPL; the transcript is inserted
  ```text              shown as is

Usage:  python3 book/build.py [--check]   (--check runs the examples, writes nothing)
"""

from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from nova import __version__  # noqa: E402
from nova.errors import NovaError  # noqa: E402
from nova.pipeline import check_source, run_source  # noqa: E402
from nova.parser import parse  # noqa: E402
from nova.tokens import KEYWORDS  # noqa: E402
from nova.builtins import BUILTINS  # noqa: E402
from nova.runtime import TYPE_NAMES  # noqa: E402

SOURCE = ROOT / "book" / "nova-book.md"
OUTPUT = ROOT / "book" / "NOVA-Book.pdf"

# ---------------------------------------------------------------- page geometry
W, H = 432.0, 648.0            # 6 x 9 inches
LEFT, RIGHT, TOP, BOTTOM = 54.0, 54.0, 62.0, 58.0
TW = W - LEFT - RIGHT          # text width
BODY, LEAD = 9.8, 14.4
CODE, CODE_LEAD = 8.2, 10.6
CODE_PAD = 7.0
CODE_CHARS = int((TW - 2 * CODE_PAD) // (0.6 * CODE))

# ---------------------------------------------------------------------- colours
INK = (0.09, 0.08, 0.12)
MUTED = (0.38, 0.37, 0.44)
BRAND = (0.72, 0.055, 0.57)     # NOVA pink, deep enough for text
BRAND2 = (0.894, 0.078, 0.706)  # NOVA pink accent (#e414b4)
BRAND_DARK = (0.047, 0.043, 0.063)  # ink (#0c0b10)
CODE_BG = (0.973, 0.969, 0.980)
OUT_BG = (0.957, 0.957, 0.965)
ERR_BG = (1.0, 0.945, 0.945)
TERM_BG = (0.06, 0.055, 0.08)
WHITE = (1, 1, 1)
CALLOUTS = {
    "Tip": ((0.93, 0.98, 0.95), (0.12, 0.62, 0.38)),
    "Note": ((0.93, 0.96, 1.0), (0.18, 0.45, 0.85)),
    "Warning": ((1.0, 0.96, 0.90), (0.88, 0.48, 0.08)),
    "Try it": ((0.99, 0.94, 0.98), BRAND),
}
SYN = {
    "keyword": ((0.72, 0.055, 0.57), "Courier-Bold"),
    "string": ((0.10, 0.52, 0.30), "Courier"),
    "number": ((0.80, 0.38, 0.05), "Courier"),
    "comment": ((0.50, 0.50, 0.56), "Courier-Oblique"),
    "builtin": ((0.05, 0.45, 0.70), "Courier"),
    "type": ((0.75, 0.15, 0.40), "Courier"),
    "plain": (INK, "Courier"),
}

# ---------------------------------------------------------------- font metrics
# Glyph widths (1/1000 em) of the standard fonts for printable ASCII 32..126.
_HELV = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
         556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
         1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
         667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
         333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
         556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584]
_HELV_B = [278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
           556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
           975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
           667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
           333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
           611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584]
# WinAnsi extras: ellipsis, quotes, bullet, dashes, times, nbsp, e-acute
_EXTRA = {0x85: (1000, 1000), 0x91: (222, 278), 0x92: (222, 278), 0x93: (333, 500),
          0x94: (333, 500), 0x95: (350, 350), 0x96: (556, 556), 0x97: (1000, 1000),
          0xD7: (584, 584), 0xA0: (278, 278), 0xE9: (556, 556), 0xB7: (278, 278)}

FONTS = {  # name -> PDF resource name
    "Helvetica": "F1", "Helvetica-Bold": "F2", "Helvetica-Oblique": "F3",
    "Courier": "F4", "Courier-Bold": "F5", "Courier-Oblique": "F6",
}


def encode(text: str) -> bytes:
    text = text.replace("→", "->").replace("←", "<-").replace("≤", "<=").replace("≥", ">=")
    try:
        return text.encode("cp1252")
    except UnicodeEncodeError as e:
        raise SystemExit(f"book: character {text[e.start]!r} cannot be printed (in: {text!r})")


def width(text: str, font: str, size: float) -> float:
    if font.startswith("Courier"):
        return len(encode(text)) * 0.6 * size
    bold = font == "Helvetica-Bold"
    table = _HELV_B if bold else _HELV
    total = 0
    for b in encode(text):
        if 32 <= b <= 126:
            total += table[b - 32]
        else:
            total += _EXTRA.get(b, (556, 556))[1 if bold else 0]
    return total * size / 1000.0


# ------------------------------------------------------------------- drawing ops
@dataclass
class Page:
    ops: list = field(default_factory=list)
    number: int | None = None      # printed page number (None = unnumbered)
    header: str | None = None      # running header (chapter title)
    links: list = field(default_factory=list)

    def text(self, x, y, s, font="Helvetica", size=BODY, color=INK):
        if s:
            self.ops.append(("t", x, y, s, font, size, color))

    def rect(self, x, y, w, h, color):
        self.ops.append(("r", x, y, w, h, color))

    def star(self, cx, cy, r, color):
        """A four-point star, the NOVA mark."""
        self.ops.append(("s", cx, cy, r, color))

    def line(self, x1, y1, x2, y2, color, lw=0.5):
        self.ops.append(("l", x1, y1, x2, y2, color, lw))


# ------------------------------------------------------------- example execution
class EchoInput(io.StringIO):
    """stdin for examples: echoes what is 'typed' into the output, like a terminal."""
    def __init__(self, lines, out):
        super().__init__("".join(l + "\n" for l in lines))
        self.out = out

    def readline(self, *args):
        line = super().readline(*args)
        self.out.write(line)
        return line


class Runner:
    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nova-book-"))
        shutil.copytree(ROOT / "examples", self.tmp / "examples")
        shutil.copy(ROOT / "examples" / "hello.nova", self.tmp / "hello.nova")
        self.count = 0

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def nova(self, code, inputs, expect_error, where):
        self.count += 1
        out = io.StringIO()
        problems = check_source(code, "main.nova")
        if problems:  # like `nova run`: report every problem the checker finds
            if not expect_error:
                raise SystemExit(f"book: example at {where} failed:\n{problems[0].render(code)}")
            return "", "\n\n".join(p.render(code) for p in problems)
        cwd = os.getcwd()
        os.chdir(self.tmp)
        try:
            run_source(code, "main.nova", stdout=out, stdin=EchoInput(inputs, out))
        except NovaError as e:
            if not expect_error:
                raise SystemExit(f"book: example at {where} failed:\n{e.render(code)}")
            return out.getvalue(), e.render(code)
        finally:
            os.chdir(cwd)
        if expect_error:
            raise SystemExit(f"book: example at {where} was expected to fail but ran")
        return out.getvalue(), None

    def terminal(self, block, where):
        env = dict(os.environ, PATH=f"{ROOT / 'bin'}{os.pathsep}{os.environ['PATH']}",
                   PYTHONPATH=str(ROOT))
        lines = []
        for line in block:
            lines.append(line)
            if line.startswith("$ "):
                self.count += 1
                r = subprocess.run(line[2:], shell=True, cwd=self.tmp, env=env, capture_output=True,
                                   text=True, timeout=60)
                lines.extend((r.stdout + r.stderr).rstrip("\n").split("\n") if (r.stdout + r.stderr) else [])
        return lines

    def repl(self, block, where):
        from nova.cli.repl import Repl
        out, err = io.StringIO(), io.StringIO()
        repl = Repl(stdin=io.StringIO(""), stdout=out, stderr=err)
        transcript, entry = [], []

        def flush():
            if not entry:
                return
            self.count += 1
            source = "\n".join(entry)
            repl.execute(source)
            text = out.getvalue() + err.getvalue()
            out.seek(0), out.truncate(), err.seek(0), err.truncate()
            transcript.extend(text.rstrip("\n").split("\n") if text else [])
            entry.clear()

        for line in block:
            if line.startswith("nova> "):
                flush()
                transcript.append(line)
                entry.append(line[6:])
            elif line.startswith("...   "):
                transcript.append(line)
                entry.append(line[6:])
        flush()
        return transcript


# ------------------------------------------------------------------ markup model
INLINE = re.compile(r"(`[^`]+`|\*\*[^*]+\*\*|\*[^*\s][^*]*\*)")


def runs(text, base="Helvetica", color=INK):
    """Split inline markup into (text, font, colour, is_code) runs."""
    out = []
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("`"):
            out.append((part[1:-1], "Courier", BRAND_DARK, True))
        elif part.startswith("**"):
            out.append((part[2:-2], "Helvetica-Bold", color, False))
        elif part.startswith("*"):
            out.append((part[1:-1], "Helvetica-Oblique", color, False))
        else:
            out.append((part, base, color, False))
    return out


def wrap_runs(rs, size, max_w):
    """Greedy line breaking over styled runs. Returns lines of (text, font, colour, code, x)."""
    words = []  # (text, font, colour, code, space_before)
    for text, font, color, code in rs:
        pieces = re.split(r"( +)", text)
        space = False
        for p in pieces:
            if not p:
                continue
            if p.startswith(" "):
                space = True
                continue
            words.append((p, font, color, code, space))
            space = False
        if text.endswith(" "):
            words.append(("", font, color, code, True))
    lines, cur, x = [], [], 0.0
    for text, font, color, code, space in words:
        fsize = size * (0.92 if code else 1)
        w = width(text, font, fsize)
        sp = width(" ", "Helvetica", size) if (space and cur) else 0
        if cur and x + sp + w > max_w and text:
            lines.append(cur)
            cur, x, sp = [], 0.0, 0
        if text:
            cur.append((text, font, color, code, x + sp))
        x += sp + w
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------- the layout
class Book:
    def __init__(self, runner: Runner):
        self.runner = runner
        self.pages: list[Page] = []
        self.y = 0.0
        self.chapter = None
        self.chapter_no = 0
        self.appendix_no = 0
        self.toc = []            # (label, title, page index)
        self.outline = []        # (title, page index)
        self.page_no = 0

    # pages -------------------------------------------------------------------
    def new_page(self, numbered=True, header=True):
        page = Page()
        if numbered:
            self.page_no += 1
            page.number = self.page_no
        page.header = self.chapter if header else None
        self.pages.append(page)
        self.y = H - TOP
        return page

    @property
    def page(self):
        return self.pages[-1]

    def need(self, h):
        if self.y - h < BOTTOM:
            self.new_page()

    # blocks ------------------------------------------------------------------
    def chapter_start(self, title):
        if title.startswith("Appendix"):
            self.appendix_no += 1
            label = f"APPENDIX {chr(64 + self.appendix_no)}"
            title = title.split(":", 1)[1].strip()
        else:
            self.chapter_no += 1
            label = f"CHAPTER {self.chapter_no}"
        self.chapter = title
        page = self.new_page(header=False)
        band = 168
        page.rect(0, H - band, W, band, BRAND_DARK)
        page.rect(0, H - band, W, 5, BRAND2)
        page.text(LEFT, H - 70, label, "Helvetica-Bold", 9, (0.95, 0.45, 0.82))
        y = H - 100
        for line in wrap_runs([(title, "Helvetica-Bold", WHITE, False)], 23, TW):
            self.draw_line(line, LEFT, y, 23)
            y -= 28
        self.toc.append((label.title(), title, len(self.pages) - 1))
        self.outline.append((f"{self.chapter_no if label.startswith('CHAPTER') else chr(64 + self.appendix_no)}. {title}",
                             len(self.pages) - 1))
        self.y = H - band - 34

    def heading(self, text, level):
        size = 14 if level == 2 else 11
        before = 16 if level == 2 else 11
        self.need(before + size + 3 * LEAD)
        self.y -= before
        color = BRAND if level == 2 else BRAND_DARK
        for line in wrap_runs(runs(text, "Helvetica-Bold", color), size, TW):
            self.y -= size
            self.draw_line(line, LEFT, self.y, size)
            self.y -= 4
        if level == 2:
            self.page.rect(LEFT, self.y - 6, 26, 1.6, BRAND2)
            self.y -= 12
        self.y -= 3

    def draw_line(self, line, x0, y, size):
        for text, font, color, code, x in line:
            if code:
                fsize = size * 0.92
                self.page.rect(x0 + x - 1.5, y - 2.2, width(text, font, fsize) + 3, fsize + 2.6, (0.945, 0.940, 0.955))
                self.page.text(x0 + x, y, text, font, fsize, color)
            else:
                self.page.text(x0 + x, y, text, font, size, color)

    def paragraph(self, text, indent=0.0, size=BODY, color=INK, bullet=None, space_after=6):
        lines = wrap_runs(runs(text, color=color), size, TW - indent)
        for i, line in enumerate(lines):
            self.need(LEAD)
            self.y -= LEAD * (size / BODY)
            if i == 0 and bullet:
                self.page.text(LEFT + indent - 11, self.y, bullet, "Helvetica-Bold" if bullet != "•" else "Helvetica",
                               size, BRAND)
            self.draw_line(line, LEFT + indent, self.y, size)
        self.y -= space_after

    def callout(self, kind, text):
        bg, accent = CALLOUTS[kind]
        inner = TW - 22
        lines = wrap_runs([(kind.upper() + "  ", "Helvetica-Bold", accent, False)] + runs(text), BODY * 0.95, inner)
        h = len(lines) * LEAD * 0.95 + 14
        self.need(h + 6)
        top = self.y - 4
        self.page.rect(LEFT, top - h, TW, h, bg)
        self.page.rect(LEFT, top - h, 3, h, accent)
        y = top - 7
        for line in lines:
            y -= LEAD * 0.95
            self.draw_line(line, LEFT + 13, y + 3, BODY * 0.95)
        self.y = top - h - 8

    def code_box(self, lines, kind, where):
        """kind: nova | output | error | terminal | text"""
        styles = {
            "nova": (CODE_BG, BRAND, "NOVA"),
            "output": (OUT_BG, MUTED, "OUTPUT"),
            "error": (ERR_BG, (0.80, 0.18, 0.18), "ERROR"),
            "terminal": (TERM_BG, BRAND2, "TERMINAL"),
            "text": (OUT_BG, MUTED, ""),
        }
        bg, accent, label = styles[kind]
        if kind != "nova":  # output may be long: wrap it; code must fit as written
            wrapped = []
            for ln in lines:
                ln = ln.expandtabs(8)
                while len(ln) > CODE_CHARS:
                    wrapped.append(ln[:CODE_CHARS])
                    ln = "  " + ln[CODE_CHARS:]
                wrapped.append(ln)
            lines = wrapped
        for ln in lines:
            if len(ln) > CODE_CHARS:
                raise SystemExit(f"book: line too long ({len(ln)} > {CODE_CHARS}) at {where}:\n{ln}")
        remaining = list(lines)
        first = True
        while remaining:
            room = int((self.y - BOTTOM - 2 * CODE_PAD - 6) // CODE_LEAD)
            if room < min(3, len(remaining)):
                self.new_page()
                continue
            chunk, remaining = remaining[:room], remaining[room:]
            h = len(chunk) * CODE_LEAD + 2 * CODE_PAD - 2
            top = self.y - 3
            self.page.rect(LEFT, top - h, TW, h, bg)
            if kind != "terminal":
                self.page.rect(LEFT, top - h, 2.5, h, accent)
            if first and label:
                lw = width(label, "Helvetica-Bold", 6.2)
                self.page.text(LEFT + TW - lw - 6, top - 8.5, label, "Helvetica-Bold", 6.2, accent)
            y = top - CODE_PAD - CODE + 1
            for ln in chunk:
                self.code_line(ln, LEFT + CODE_PAD + 2, y, kind)
                y -= CODE_LEAD
            self.y = top - h - 4
            first = False
        self.y -= 4

    def code_line(self, ln, x, y, kind):
        if kind == "nova":
            for text, style in highlight(ln):
                color, font = SYN[style]
                self.page.text(x, y, text, font, CODE, color)
                x += len(encode(text)) * 0.6 * CODE
        elif kind == "terminal":
            if ln.startswith("$ "):
                self.page.text(x, y, "$ ", "Courier-Bold", CODE, BRAND2)
                self.page.text(x + 1.2 * CODE, y, ln[2:], "Courier-Bold", CODE, WHITE)
            else:
                self.page.text(x, y, ln, "Courier", CODE, (0.85, 0.84, 0.88))
        elif kind == "error":
            self.page.text(x, y, ln, "Courier", CODE, (0.55, 0.08, 0.08))
        else:
            if kind == "output" and (ln.startswith("nova> ") or ln.startswith("...   ")):
                self.page.text(x, y, ln[:6], "Courier-Bold", CODE, BRAND)
                self._repl_input(ln[6:], x + 6 * 0.6 * CODE, y)
            else:
                self.page.text(x, y, ln, "Courier", CODE, INK)

    def _repl_input(self, text, x, y):
        for piece, style in highlight(text):
            color, font = SYN[style]
            self.page.text(x, y, piece, font, CODE, color)
            x += len(encode(piece)) * 0.6 * CODE

    def table(self, rows):
        header, body = rows[0], rows[1:]
        n = len(header)
        size = 8.6
        natural = [max(width(re.sub(r"[`*]", "", r[i]) if i < len(r) else "", "Helvetica", size) for r in rows) + 10
                   for i in range(n)]
        total = sum(natural)
        widths = [TW * w / total for w in natural] if total > TW else [w * TW / total for w in natural]
        # don't stretch narrow tables too much
        if total < TW * 0.7:
            widths = [w * 1.15 for w in natural]
        lead = size * 1.4

        def row_lines(row, bold):
            cells = []
            for i in range(n):
                txt = row[i] if i < len(row) else ""
                rs = runs(txt, "Helvetica-Bold" if bold else "Helvetica", WHITE if bold else INK)
                cells.append(wrap_runs(rs, size, widths[i] - 8) or [[]])
            return cells

        def draw(row, bold, shade):
            cells = row_lines(row, bold)
            h = max(len(c) for c in cells) * lead + 6
            if self.y - h < BOTTOM:
                self.new_page()
                if not bold:
                    draw(header, True, False)
            top = self.y
            if bold:
                self.page.rect(LEFT, top - h, sum(widths), h, BRAND)
            elif shade:
                self.page.rect(LEFT, top - h, sum(widths), h, (0.973, 0.969, 0.980))
            x = LEFT
            for i, c in enumerate(cells):
                y = top - 3
                for line in c:
                    y -= lead
                    self.draw_line(line, x + 4, y + 2.5, size)
                x += widths[i]
            self.y = top - h

        self.need(lead * 3)
        self.y -= 4
        draw(header, True, False)
        for i, row in enumerate(body):
            draw(row, False, i % 2 == 1)
        self.page.line(LEFT, self.y, LEFT + sum(widths), self.y, (0.84, 0.83, 0.87), 0.6)
        self.y -= 10


KW = set(KEYWORDS)
BI = set(BUILTINS)
TY = set(TYPE_NAMES)
TOKEN = re.compile(r"""(?P<comment>\#.*$)|(?P<string>"(?:\\.|[^"\\])*"?|'(?:\\.|[^'\\])*'?)|"""
                   r"""(?P<number>\b\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?\d+)?\b)|(?P<word>[A-Za-z_]\w*)|(?P<other>.)""")


def highlight(line):
    out = []
    for m in TOKEN.finditer(line):
        kind = m.lastgroup
        text = m.group()
        if kind == "word":
            kind = "keyword" if text in KW else "builtin" if text in BI else "type" if text in TY else "plain"
        elif kind == "other":
            kind = "plain"
        if out and out[-1][1] == kind:
            out[-1] = (out[-1][0] + text, kind)
        else:
            out.append((text, kind))
    return out


# ------------------------------------------------------------------- the parser
def build_pages(text: str, runner: Runner) -> Book:
    book = Book(runner)
    lines = text.split("\n")
    i = 0
    para: list[str] = []

    def flush_para():
        if para:
            book.paragraph(" ".join(s.strip() for s in para))
            para.clear()

    while i < len(lines):
        line = lines[i]
        where = f"nova-book.md:{i + 1}"
        if line.startswith("<!--"):
            while "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        if line.startswith("```"):
            flush_para()
            info = line[3:].strip()
            body = []
            i += 1
            while not lines[i].startswith("```"):
                body.append(lines[i])
                i += 1
            i += 1
            render_block(book, info, body, where)
            continue
        if line.startswith("# "):
            flush_para()
            book.chapter_start(line[2:].strip())
        elif line.startswith("## "):
            flush_para()
            book.heading(line[3:].strip(), 2)
        elif line.startswith("### "):
            flush_para()
            book.heading(line[4:].strip(), 3)
        elif line.strip() == "\\pagebreak":
            flush_para()
            book.new_page()
        elif line.startswith("> "):
            flush_para()
            quote = [line[2:]]
            while i + 1 < len(lines) and lines[i + 1].startswith("> "):
                i += 1
                quote.append(lines[i][2:])
            joined = " ".join(q.strip() for q in quote)
            kind, _, rest = joined.partition(":")
            if kind not in CALLOUTS:
                raise SystemExit(f"book: unknown callout '{kind}' at {where}")
            book.callout(kind, rest.strip())
        elif line.startswith("|"):
            flush_para()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            book.table(rows)
            continue
        elif re.match(r"^(- |\d+\. )", line):
            flush_para()
            m = re.match(r"^(- |(\d+)\. )(.*)", line)
            item = [m.group(3)]
            while i + 1 < len(lines) and lines[i + 1].startswith("  ") and lines[i + 1].strip():
                i += 1
                item.append(lines[i].strip())
            bullet = "•" if m.group(1) == "- " else f"{m.group(2)}."
            book.paragraph(" ".join(item), indent=14, bullet=bullet, space_after=2)
            if not (i + 1 < len(lines) and re.match(r"^(- |\d+\. )", lines[i + 1])):
                book.y -= 4
        elif line.strip() == "":
            flush_para()
        else:
            para.append(line)
        i += 1
    flush_para()
    return book


def render_block(book: Book, info: str, body: list[str], where: str):
    runner = book.runner
    parts = info.split()
    lang = parts[0] if parts else "text"
    opts = parts[1:]
    if lang == "nova":
        code = "\n".join(body) + "\n"
        book.code_box(body, "nova", where)
        if "norun" in opts:
            try:
                parse(code, "main.nova")
            except NovaError as e:
                raise SystemExit(f"book: norun example at {where} is not valid NOVA:\n{e.render(code)}")
            return
        inputs = []
        for o in opts:
            if o.startswith("input="):
                inputs = o[6:].split(";")
        output, error = runner.nova(code, inputs, "error" in opts, where)
        if output:
            book.code_box(output.rstrip("\n").split("\n"), "output", where)
        if error:
            book.code_box(error.split("\n"), "error", where)
    elif lang == "terminal":
        book.code_box(runner.terminal(body, where), "terminal", where)
    elif lang == "repl":
        book.code_box(runner.repl(body, where), "output", where)
    else:
        book.code_box(body, "text", where)


# -------------------------------------------------------------- front matter
def front_matter(book: Book) -> list[Page]:
    pages = []
    # Cover
    cover = Page()
    soft = (0.62, 0.61, 0.68)
    cover.rect(0, 0, W, H, BRAND_DARK)
    cover.star(W - 118, H - 150, 62, BRAND2)       # the NOVA mark
    cover.star(W - 62, H - 72, 9, (0.95, 0.55, 0.85))
    cover.text(LEFT, H - 120, "THE LANGUAGE BOOK", "Courier-Bold", 10, BRAND2)
    cover.text(LEFT, H - 290, "NOVA", "Helvetica-Bold", 78, WHITE)
    cover.rect(LEFT, H - 312, 48, 3, BRAND2)
    cover.text(LEFT, H - 345, "Learn a readable, strongly typed language", "Helvetica", 12, (0.86, 0.85, 0.90))
    cover.text(LEFT, H - 362, "and see how it was built, from source code", "Helvetica", 12, (0.86, 0.85, 0.90))
    cover.text(LEFT, H - 379, "to running program.", "Helvetica", 12, (0.86, 0.85, 0.90))
    cover.line(LEFT, 120, W - RIGHT, 120, (0.22, 0.21, 0.27), 0.6)
    cover.text(LEFT, 92, "Ram Mukesh Yadav", "Helvetica-Bold", 13, WHITE)
    cover.text(LEFT, 74, f"Covers NOVA {__version__}", "Helvetica", 9.5, soft)
    pages.append(cover)

    # Copyright / about this book
    info = Page()
    y = H - 120
    lines = [
        ("NOVA: The Language Book", "Helvetica-Bold", 12, INK),
        (f"Edition for NOVA {__version__}", "Helvetica", 9.5, MUTED),
        ("", "Helvetica", 9.5, INK),
        ("Written by Ram Mukesh Yadav.", "Helvetica", 9.5, INK),
        ("Text and code released under the MIT License.", "Helvetica", 9.5, INK),
        ("", "Helvetica", 9.5, INK),
        ("Every example in this book was run while the book was built,", "Helvetica", 9.5, INK),
        ("and the output you see is the real output of that NOVA version.", "Helvetica", 9.5, INK),
        ("", "Helvetica", 9.5, INK),
        ("Source code: github.com/urstrulyrammukesh/nova", "Helvetica", 9.5, BRAND),
        ("The book itself is built from book/nova-book.md", "Helvetica", 9.5, INK),
        ("with:  python3 book/build.py", "Courier", 9, BRAND_DARK),
    ]
    for text, font, size, color in lines:
        info.text(LEFT, y, text, font, size, color)
        y -= 15
    pages.append(info)

    # Contents
    per_page = 26
    entries = book.toc
    for start in range(0, len(entries), per_page):
        toc = Page()
        y = H - TOP - 10
        if start == 0:
            toc.text(LEFT, y, "Contents", "Helvetica-Bold", 22, BRAND_DARK)
            toc.rect(LEFT, y - 10, 30, 2, BRAND2)
            y -= 42
        for label, title, page_index in entries[start:start + per_page]:
            num = str(book.pages[page_index].number)
            toc.text(LEFT, y, label, "Helvetica", 7.5, MUTED)
            t = title if width(title, "Helvetica", 10) < TW - 90 else title[:44] + "..."
            toc.text(LEFT + 68, y, t, "Helvetica", 10, INK)
            nw = width(num, "Helvetica-Bold", 10)
            tx = LEFT + 68 + width(t, "Helvetica", 10) + 6
            dots = "." * max(int((LEFT + TW - nw - 6 - tx) / width(".", "Helvetica", 10)), 0)
            toc.text(tx, y, dots, "Helvetica", 10, (0.78, 0.77, 0.80))
            toc.text(LEFT + TW - nw, y, num, "Helvetica-Bold", 10, BRAND)
            toc.links.append((LEFT, y - 3, LEFT + TW, y + 10, page_index))
            y -= 19
        pages.append(toc)
    return pages


def decorate(page: Page):
    if page.number is not None:
        num = str(page.number)
        page.text((W - width(num, "Helvetica", 8)) / 2, 30, num, "Helvetica", 8, MUTED)
    if page.header:
        page.text(LEFT, H - 34, "NOVA: The Language Book", "Helvetica", 7.2, MUTED)
        hw = width(page.header, "Helvetica-Oblique", 7.2)
        page.text(W - RIGHT - hw, H - 34, page.header, "Helvetica-Oblique", 7.2, MUTED)
        page.line(LEFT, H - 40, W - RIGHT, H - 40, (0.86, 0.85, 0.92), 0.5)


# ----------------------------------------------------------------- PDF writer
def pdf_string(s: str) -> bytes:
    b = encode(s)
    return b"(" + b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)") + b")"


def content_stream(page: Page) -> bytes:
    out = []
    for op in page.ops:
        if op[0] == "r":
            _, x, y, w, h, (r, g, b) = op
            out.append(f"{r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f".encode())
        elif op[0] == "s":
            _, cx, cy, rad, (r, g, b) = op
            k = rad * 0.14  # how far the curves bow towards the centre
            pts = [(cx, cy + rad), (cx + rad, cy), (cx, cy - rad), (cx - rad, cy)]
            ctl = [(cx + k, cy + k), (cx + k, cy - k), (cx - k, cy - k), (cx - k, cy + k)]
            path = [f"{pts[0][0]:.2f} {pts[0][1]:.2f} m"]
            for i in range(4):
                (qx, qy), (nx, ny) = ctl[i], pts[(i + 1) % 4]
                path.append(f"{qx:.2f} {qy:.2f} {qx:.2f} {qy:.2f} {nx:.2f} {ny:.2f} c")
            out.append(f"{r:.3f} {g:.3f} {b:.3f} rg ".encode() + " ".join(path).encode() + b" h f")
        elif op[0] == "l":
            _, x1, y1, x2, y2, (r, g, b), lw = op
            out.append(f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w {x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S".encode())
        else:
            _, x, y, s, font, size, (r, g, b) = op
            out.append(f"BT /{FONTS[font]} {size:.2f} Tf {r:.3f} {g:.3f} {b:.3f} rg {x:.2f} {y:.2f} Td ".encode()
                       + pdf_string(s) + b" Tj ET")
    return b"\n".join(out)


def write_pdf(pages: list[Page], outline: list, path: Path):
    objects: list[bytes] = []

    def add(obj: bytes) -> int:
        objects.append(obj)
        return len(objects)

    catalog_id = add(b"")
    pages_id = add(b"")
    font_ids = {}
    for name, res in FONTS.items():
        font_ids[res] = add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{name} /Encoding /WinAnsiEncoding >>".encode())
    fonts = " ".join(f"/{res} {oid} 0 R" for res, oid in font_ids.items())
    page_ids = []
    # reserve page objects first so links can point at any page
    for _ in pages:
        page_ids.append(add(b""))
    for page, pid in zip(pages, page_ids):
        data = zlib.compress(content_stream(page))
        cid = add(f"<< /Length {len(data)} /Filter /FlateDecode >>\nstream\n".encode() + data + b"\nendstream")
        annots = ""
        if page.links:
            ids = []
            for x1, y1, x2, y2, target in page.links:
                ids.append(add(f"<< /Type /Annot /Subtype /Link /Rect [{x1:.1f} {y1:.1f} {x2:.1f} {y2:.1f}] "
                               f"/Border [0 0 0] /Dest [{page_ids[target]} 0 R /XYZ null null null] >>".encode()))
            annots = " /Annots [" + " ".join(f"{i} 0 R" for i in ids) + "]"
        objects[pid - 1] = (f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 {W:.0f} {H:.0f}] "
                            f"/Resources << /Font << {fonts} >> >> /Contents {cid} 0 R{annots} >>").encode()
    objects[pages_id - 1] = (f"<< /Type /Pages /Kids [{' '.join(f'{p} 0 R' for p in page_ids)}] "
                             f"/Count {len(page_ids)} >>").encode()
    # bookmarks
    outline_id = add(b"")
    item_ids = [add(b"") for _ in outline]
    for k, ((title, page_index), oid) in enumerate(zip(outline, item_ids)):
        links = ""
        if k > 0:
            links += f" /Prev {item_ids[k - 1]} 0 R"
        if k + 1 < len(item_ids):
            links += f" /Next {item_ids[k + 1]} 0 R"
        objects[oid - 1] = (b"<< /Title " + pdf_string(title) +
                            f" /Parent {outline_id} 0 R /Dest [{page_ids[page_index]} 0 R /XYZ null null null]{links} >>".encode())
    objects[outline_id - 1] = (f"<< /Type /Outlines /First {item_ids[0]} 0 R /Last {item_ids[-1]} 0 R "
                               f"/Count {len(item_ids)} >>").encode()
    info_id = add(b"<< /Title " + pdf_string("NOVA: The Language Book") + b" /Author " +
                  pdf_string("Ram Mukesh Yadav") + b" /Creator (NOVA book/build.py) >>")
    objects[catalog_id - 1] = (f"<< /Type /Catalog /Pages {pages_id} 0 R /Outlines {outline_id} 0 R "
                               f"/PageMode /UseOutlines >>").encode()

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for n, obj in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf += f"{n} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(buf)
    buf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        buf += f"{off:010d} 00000 n \n".encode()
    buf += (f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R /Info {info_id} 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    path.write_bytes(bytes(buf))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    runner = Runner()
    try:
        book = build_pages(SOURCE.read_text(encoding="utf-8"), runner)
    finally:
        runner.close()
    front = front_matter(book)
    offset = len(front)
    for page in book.pages:
        decorate(page)
        page.links = [(a, b, c, d, t + offset) for a, b, c, d, t in page.links]
    for page in front:
        page.links = [(a, b, c, d, t + offset) for a, b, c, d, t in page.links]
    all_pages = front + book.pages
    outline = [("Contents", 2)] + [(title, idx + offset) for title, idx in book.outline]
    print(f"{runner.count} examples run, {len(all_pages)} pages")
    if "--check" in argv:
        return 0
    write_pdf(all_pages, outline, OUTPUT)
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
