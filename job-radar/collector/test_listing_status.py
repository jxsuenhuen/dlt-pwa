import unittest
from listing_status import is_open_listing


class ListingStatusTests(unittest.TestCase):
    def test_open_apply_text_is_not_marked_closed(self):
        self.assertTrue(is_open_listing("Suzhou Operations role. Apply for this job."))

    def test_english_closed_signals_are_rejected(self):
        phrases = (
            "Position has been filled",
            "Job is closed",
            "No longer available",
            "Applications are closed",
            "Expired",
            "Position is no longer available",
            "This job posting is no longer active",
            "This job opening is closed",
            "No longer accepting applications",
            "The vacancy has been filled",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertFalse(is_open_listing(phrase))

    def test_chinese_closed_signals_are_rejected(self):
        phrases = (
            "职位已关闭",
            "职位已过期",
            "停止招聘",
            "已招满",
            "不再接受申请",
            "停止接受申请",
            "招聘已结束",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertFalse(is_open_listing(phrase))

    def test_empty_text_is_not_assumed_closed(self):
        self.assertTrue(is_open_listing(""))

    def test_unrelated_footer_text_does_not_close_listing(self):
        self.assertTrue(is_open_listing("Contact us for more information. Our previous vacancy has expired."))


if __name__ == "__main__":
    unittest.main()
