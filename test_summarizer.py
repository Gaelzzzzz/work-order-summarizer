import io
from contextlib import redirect_stdout
import unittest
from unittest.mock import patch

import summarizer


class TestSummarizer(unittest.TestCase):
    def test_expands_jargon_and_builds_messages(self) -> None:
        raw = "- chkd psu & repl faulty ssd\n- cfg dns w/ new router"
        result = summarizer.summarize_notes(raw, customer_name="Alex", order_id="WO-42")

        self.assertEqual(result["subject"], "Work Order #WO-42 Completed - Summary")
        self.assertIn("Hi Alex,", result["email_body"])
        self.assertIn("Checked power supply & replaced faulty solid-state drive.", result["email_body"])
        self.assertIn("Configured domain name settings (DNS) with new router.", result["email_body"])
        self.assertTrue(result["sms_body"].startswith("Work order #WO-42 complete: "))
        self.assertLessEqual(len(result["sms_body"]), 300)

    def test_empty_notes_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            summarizer.summarize_notes("   \n  ")

    def test_sms_truncates_long_notes(self) -> None:
        raw = "\n".join(f"- Step {i}: checked hardware and updated firmware" for i in range(15))
        result = summarizer.summarize_notes(raw)
        self.assertLessEqual(len(result["sms_body"]), 300)
        self.assertTrue(result["sms_body"].endswith("..."))

    def test_cli_dry_run_prints_without_sending(self) -> None:
        buf = io.StringIO()
        with patch("summarizer.send_email") as mock_email, patch("summarizer.send_sms") as mock_sms:
            with redirect_stdout(buf):
                code = summarizer.main(["--notes", "repl ram", "--email", "a@b.com", "--phone", "+15550001111", "--dry-run"])
        self.assertEqual(code, 0)
        mock_email.assert_not_called()
        mock_sms.assert_not_called()
        self.assertIn("Replaced memory (RAM).", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
