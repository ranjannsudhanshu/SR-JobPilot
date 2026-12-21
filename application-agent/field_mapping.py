import re


PROTECTED_WORDS = re.compile(
    r"captcha|one.?time|otp|password|authorize|authorization|consent|"
    r"eligib|sponsor|visa|disabil|veteran|gender|race|ethnic|"
    r"criminal|background.?check|terms|privacy|agree|company|employer|"
    r"recruiter|referrer|emergency",
    re.I,
)
