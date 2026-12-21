import unittest

from submission_policy import is_safe_submit_label


class SubmitPolicyTests(unittest.TestCase):
    def test_recognizes_explicit_final_submit_labels(self):
        for label in (
            "Apply",
            "Apply now",
            "Submit",
            "Submit application",
            "Submit your application",
            "Send application",
            "Complete application",
        ):
            with self.subTest(label=label):
                self.assertTrue(is_safe_submit_label(label))

    def test_rejects_navigation_and_ambiguous_controls(self):
        for label in ("Next", "Continue", "Save", "Review", "Finish", "Send", ""):
            with self.subTest(label=label):
                self.assertFalse(is_safe_submit_label(label))

    def test_rejects_protected_or_legal_controls(self):
        for label in ("Agree and submit", "Authorize application", "Submit consent", "OTP Submit"):
            with self.subTest(label=label):
                self.assertFalse(is_safe_submit_label(label))


if __name__ == "__main__":
    unittest.main()
