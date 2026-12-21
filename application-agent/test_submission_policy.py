import unittest

from submission_policy import is_safe_submit_label


class SubmitPolicyTests(unittest.TestCase):
    def test_recognizes_explicit_final_submit_labels_on_submit_controls(self):
        for label in (
            "Submit",
            "Submit application",
            "Submit your application",
            "Send application",
            "Send my application",
        ):
            with self.subTest(label=label):
                self.assertTrue(is_safe_submit_label(label, "submit"))

    def test_rejects_navigation_and_ambiguous_controls(self):
        for label in ("Next", "Continue", "Save", "Review", "Apply", "Apply now", "Send", ""):
            with self.subTest(label=label):
                self.assertFalse(is_safe_submit_label(label, "submit"))

    def test_rejects_non_submit_html_controls_even_with_submit_text(self):
        for control_type in ("button", "reset", "text", ""):
            with self.subTest(control_type=control_type):
                self.assertFalse(is_safe_submit_label("Submit application", control_type))

    def test_rejects_protected_or_legal_controls(self):
        for label in ("Agree and submit", "Authorize application", "Submit consent", "OTP Submit"):
            with self.subTest(label=label):
                self.assertFalse(is_safe_submit_label(label, "submit"))


if __name__ == "__main__":
    unittest.main()
