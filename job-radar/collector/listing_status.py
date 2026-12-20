"""Conservative public-listing availability checks (stdlib only)."""
import re

CLOSED = re.compile(
    r"no longer available|position has been filled|position is no longer available|"
    r"job is closed|job posting is no longer active|job opening is closed|"
    r"applications are closed|not accepting applications|no longer accepting applications|"
    r"vacancy has been filled|expired|"
    r"职位已关闭|职位已结束|职位已过期|停止招聘|职位已下架|已招满|"
    r"不再接受申请|停止接受申请|招聘已结束",
    re.I,
)


def is_open_listing(text):
    """Return False only when the posting contains an explicit closure signal."""
    return not bool(CLOSED.search(text or ""))
