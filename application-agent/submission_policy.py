"""Submission controls for the local, user-confirmed application agent."""
import re


_PROTECTED = re.compile(
    r"captcha|one.?time|\botp\b|password|consent|privacy|terms|agree|authorize|"
    r"eligib|sponsor|visa|disabil|veteran|gender|race|ethnic|criminal|background",
    re.I,
)
_ALLOWED_LABELS = {
    "submit",
    "submit application",
    "submit your application",
    "send application",
    "send my application",
}


def is_safe_submit_label(label: str, control_type: str = "") -> bool:
    """Require a real HTML submit control and an explicit final-submit label."""
    normalized = re.sub(r"[^a-z0-9]+", " ", (label or "").lower()).strip()
    if control_type.lower() != "submit" or not normalized or _PROTECTED.search(normalized):
        return False
    return normalized in _ALLOWED_LABELS
