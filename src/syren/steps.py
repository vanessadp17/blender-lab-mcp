import sys
from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from time import sleep
from typing import Self

import questionary
from prompt_toolkit.formatted_text import StyleAndTextTuples
from prompt_toolkit.layout import FormattedTextControl, HSplit, Layout, Window
from rich.console import Console
from rich.text import Text

LINE = "\U00002502"
FIRST = "\U0000250c"
LAST = "\U00002514"
QUESTION = "\U000025c6"
SIGNS = {
    "ok": ("\U000025cf", "green"),
    "!": ("\U000025b2", "yellow"),
    "failed": ("\U000025a0", "red"),
}
PLAIN_WIDTH = 8
PAUSE_S = 0.5
MENU_STYLE = questionary.Style(
    [
        ("qmark", "fg:ansicyan bold"),
        ("sign", "fg:ansicyan bold"),
        ("detail", "fg:ansibrightblack"),
        ("warning", "fg:ansiyellow"),
        ("question", "nobold"),
        ("pointer", "fg:ansigreen bold"),
        ("highlighted", "fg:ansigreen bold"),
        ("answer", "nobold"),
    ]
)


@dataclass(frozen=True)
class Steps:
    console: Console
    errors: Console
    plain: bool
    interactive: bool

    @classmethod
    def for_terminal(cls) -> Self:
        signs = LINE + FIRST + LAST + QUESTION + "".join(sign for sign, _ in SIGNS.values())
        try:
            signs.encode(sys.stdout.encoding or "ascii")
            drawable = sys.stdout.isatty()
        except UnicodeEncodeError:
            drawable = False
        return cls(
            Console(),
            Console(stderr=True),
            plain=not drawable,
            interactive=drawable and sys.stdin.isatty(),
        )

    def start(self, title: str) -> None:
        if self.plain:
            self._print(self.console, title)
            return
        self._print(self.console, "")
        self._print(self.console, f"{FIRST}  ", "dim", title, "bold")
        self._gap()

    def done(self, title: str, *details: str) -> None:
        self._step(self.console, "ok", title, details)

    def todo(self, title: str, *details: str) -> None:
        self._step(self.console, "!", title, details)

    def failed(self, title: str, *details: str) -> None:
        self._step(self.errors, "failed", title, details)

    def finish(self, text: str) -> None:
        self._print(self.console, "" if self.plain else f"{LAST}  ", "dim", text, "bold")

    def working(self, text: str) -> AbstractContextManager[object]:
        return nullcontext() if self.plain else self.console.status(text)

    def choose(
        self,
        title: str,
        details: Sequence[str],
        choices: Mapping[str, str],
        *,
        warning: str = "",
    ) -> str:
        header: StyleAndTextTuples = [("class:sign", f"{QUESTION}  "), ("", title)]
        header += [("class:detail", f"\n{LINE}  {detail}") for detail in details]
        if warning:
            sign, _ = SIGNS["!"]
            header += [("class:detail", f"\n{LINE}  "), ("class:warning", f"{sign} {warning}")]
        question = questionary.select(
            "",
            [questionary.Choice(text, value) for value, text in choices.items()],
            qmark=LINE,
            pointer="  >",
            instruction=" ",
            style=questionary.Style(
                [*MENU_STYLE.style_rules, ("qmark", "fg:ansibrightblack nobold")]
            ),
            erase_when_done=True,
        )
        # questionary has one style for the whole question, so the coloured lines go above it
        menu = question.application.layout
        above = Window(FormattedTextControl(header), dont_extend_height=True, wrap_lines=True)
        question.application.layout = Layout(HSplit([above, menu.container]), menu.current_window)
        return question.unsafe_ask()

    def consent(self, title: str, *details: str, warning: str = "") -> bool:
        return self.choose(title, details, {"yes": "Yes", "no": "No"}, warning=warning) == "yes"

    def folder(self, title: str, current: str) -> str:
        return questionary.path(
            title,
            default=current,
            only_directories=True,
            qmark=f"{QUESTION} ",
            style=MENU_STYLE,
            erase_when_done=True,
        ).unsafe_ask()

    def _step(self, console: Console, word: str, title: str, details: Sequence[str]) -> None:
        sign, colour = SIGNS[word]
        lines = [line for detail in details for line in detail.splitlines()]
        if self.plain:
            self._print(console, f"{word:<{PLAIN_WIDTH}}{title}")
            for line in lines:
                self._print(console, " " * PLAIN_WIDTH + line)
            return
        self._print(console, f"{sign}  ", colour, title)
        for line in lines:
            self._print(console, f"{LINE}  {line}", "dim")
        self._gap()

    def _gap(self) -> None:
        self._print(self.console, LINE, "dim")
        with self.working(""):
            sleep(PAUSE_S)

    @staticmethod
    def _print(console: Console, *parts: str) -> None:
        styled = [*parts, ""] if len(parts) % 2 else list(parts)
        pairs = zip(styled[::2], styled[1::2], strict=True)
        console.print(Text.assemble(*pairs), soft_wrap=True)
