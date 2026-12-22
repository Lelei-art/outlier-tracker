import unittest

from script_writer import check


def script(hooks=("One short hook", "Another short hook", "A third one"), body="word " * 80):
    numbered = "\n".join(f"{n}. {hook}" for n, hook in enumerate(hooks, 1))
    return f"# Title\n\n## Hooks\n{numbered}\n\n## Script\n{body}\n"


class CheckTests(unittest.TestCase):
    def test_good_script_passes(self):
        self.assertEqual(check(script()), [])

    def test_missing_hook_and_short_script_are_caught(self):
        self.assertEqual(len(check(script(hooks=("Only one",), body="too short"))), 2)

    def test_long_hook_is_caught(self):
        self.assertIn("Hook 1", check(script(hooks=("word " * 13, "b", "c")))[0])

    def test_overworked_phrase_is_caught(self):
        self.assertIn("insane", check(script(body="This is INSANE. " + "word " * 70))[0])

    def test_unverified_claim_blocks_filming(self):
        self.assertIn("[CHECK]", check(script(body="It is free [CHECK]. " + "word " * 70))[0])


if __name__ == "__main__":
    unittest.main()
