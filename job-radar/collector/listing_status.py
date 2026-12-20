"""Conservative public-listing availability checks (stdlib only)."""
import re

CLOSED = re.compile(
    r"no longer available|position has been filled|job is closed|"
    r"applications are closed|not accepting applications|expired|"
    r"职位已关闭|职位已结束|职位已过期|停止招聘|职位已下架|已招满",
    re.I,
)

def is_open_listing(text):
    """Return False when the posting itself contains an explicit closure signal."""
    return not bool(CLOSED.search(text or ""))
