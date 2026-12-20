import unittest
from listing_status import is_open_listing

class ListingStatusTests(unittest.TestCase):
    def test_open_apply_text_is_not_marked_closed(self):
        self.assertTrue(is_open_listing("Suzhou Operations role. Apply for this job."))

    def test_english_closed_signals_are_rejected(self):
        for phrase in ("Position has been filled", "Job is closed", "No longer available", "Applications are closed", "Expired"):
            with self.subTest(phrase=phrase):
                self.assertFalse(is_open_listing(phrase))

    def test_chinese_closed_signals_are_rejected(self):
        for phrase in ("职位已关闭", "职位已过期", "停止招聘", "已招满"):
            with self.subTest(phrase=phrase):
                self.assertFalse(is_open_listing(phrase))

    def test_empty_text_is_not_assumed_closed(self):
        self.assertTrue(is_open_listing(""))

if __name__ == "__main__":
    unittest.main()
