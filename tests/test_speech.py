"""Final-answer speech regressions adapted from Hermes HA."""

import unittest

from custom_components.pi_roam.speech import clean_speech

EMOJI = (
    "🌞",
    "☀️",
    "👍🏽",
    "👩🏽‍💻",
    "👨‍👩‍👧‍👦",
    "🏳️‍🌈",
    "🇪🇸",
    "1️⃣",
    "2⃣",
    "#️⃣",
    "*️⃣",
    "❤️",
    "©️",
    "↔️",
    "➕️",
    "🏴\U000e0067\U000e0062\U000e0065\U000e006e\U000e0067\U000e007f",
)
MEANINGFUL_TEXT = (
    "21 °C, 70 °F, 50%, 12 €, £5, $10, ¥200. "
    "2 × 3 = 6; 8 ÷ 2 = 4; 5 − 2 = 3; ±2; x ≤ 5; x ≥ 1; √9; π ≈ 3.14; "
    "a ↔ b; 2 ➕ 3 = 5; 6 ➗ 2 = 3; © 2026; ®; ™; #2; 2 * 3 = 6. "
    "Español, 日本語, العربية, फ़ाइल, ക്\u200dഷ."
)


class SpeechCleanupTests(unittest.TestCase):
    def test_final_speech_removes_emoji_sequences(self):
        for emoji in EMOJI:
            with self.subTest(emoji=emoji):
                self.assertEqual(
                    clean_speech(f"**¿A qué hora?** {emoji}"),
                    "¿A qué hora?",
                )
                self.assertEqual(clean_speech(emoji), "")

    def test_emoji_only_link_does_not_leave_a_spoken_url(self):
        for markup in (
            "[🌞](https://example.com/x)",
            "[1️⃣](https://example.com/x)",
            "![🌞](https://example.com/x.png)",
            "[](https://example.com/x)",
        ):
            with self.subTest(markup=markup):
                self.assertEqual(clean_speech(markup), "")
                self.assertEqual(clean_speech(f"Ready? {markup}"), "Ready?")

    def test_nested_and_escaped_link_labels_never_expose_destination(self):
        cases = (
            ("[array[0]](https://example.com/private)", "array[0]"),
            (r"[array\]0](https://example.com/private)", r"array\]0"),
            ("![photo[0]](https://example.com/private)", "photo[0]"),
            (
                "[nested [inner] label](https://example.com/private_(x))",
                "nested [inner] label",
            ),
            ("[![img](https://evil.com/token)](https://other.example/x)", "img"),
            (
                "[a [inner](https://evil.com/token) z](https://other.example/x)",
                "a inner z",
            ),
            (r"[label\](https://evil.com/token)", "label\\"),
            ("[a]](https://evil.com/token)", "a]"),
            ("[[a](https://evil.com/token)](https://other.example/x)", "a"),
        )
        for markup, label in cases:
            text = f"Read {markup} now."
            expected = f"Read {label} now."
            with self.subTest(markup=markup):
                self.assertEqual(clean_speech(text), expected)

    def test_meaningful_symbols(self):
        self.assertEqual(clean_speech(MEANINGFUL_TEXT), MEANINGFUL_TEXT)
