"""Turn the set of arrows that are down into arrow key presses and releases."""

from typing import Protocol

from pynput.keyboard import Key

KEY_FOR_ARROW = {"left": Key.left, "down": Key.down, "up": Key.up, "right": Key.right}


class Keyboard(Protocol):
    def press(self, key: Key) -> None: ...
    def release(self, key: Key) -> None: ...


def send_changes(keyboard: Keyboard, before: frozenset[str], after: frozenset[str]) -> None:
    for arrow in before - after:
        keyboard.release(KEY_FOR_ARROW[arrow])
    for arrow in after - before:
        keyboard.press(KEY_FOR_ARROW[arrow])
