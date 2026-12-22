import unittest

from pynput.keyboard import Key

from airddr.keys import send_changes


class RecordingKeyboard:
    def __init__(self):
        self.events = []

    def press(self, key):
        self.events.append(("press", key))

    def release(self, key):
        self.events.append(("release", key))


class SendChangesTest(unittest.TestCase):
    def test_only_changes_are_sent(self):
        keyboard = RecordingKeyboard()
        send_changes(keyboard, frozenset({"left", "up"}), frozenset({"up", "right"}))
        self.assertEqual(keyboard.events, [("release", Key.left), ("press", Key.right)])

    def test_holding_sends_nothing(self):
        keyboard = RecordingKeyboard()
        send_changes(keyboard, frozenset({"left"}), frozenset({"left"}))
        self.assertEqual(keyboard.events, [])
