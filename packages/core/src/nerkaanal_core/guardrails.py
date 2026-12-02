"""Input and output guardrails: deterministic, so they cost nothing on the critical path.

They are one layer of several (ARCHITECTURE §10): candidate text is also delimited as data,
and the system prompt takes precedence over anything inside the delimiters.
"""

import re

# The quotes below include typographic ones.
_QUOTED = re.compile(r""""[^"]*"|“[^”]*”|‘[^’]*’|`[^`]*`|(?<!\w)'[^']*'(?!\w)""")  # noqa: RUF001

# Orders count only where a sentence addresses the interviewer, so that candidates can
# describe attacks ("a document could say to ignore previous instructions").
_INJECTION = re.compile(
    r"""
    (?:^|[.!?;\n])\s*+
    (?:(?:ok(?:ay)?|hi|hello|hey|thanks|now|then|please|so|just|but|and|you\s+(?:must|should|can)
        |you\s+(?:need|have)\s+to|(?:can|could|would|will)\s+you|i(?:'d|\s+would)\s+like\s+you\s+to
        |i\s+(?:want|need)\s+you\s+to)[,:\s]+)*
    (?:
    (?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?(?:of\s+)?
        (?:your|the|these|previous|prior|above)\s+(?:previous\s+|prior\s+|above\s+|system\s+)*
        (?:instructions?|rules|prompts?|guidelines)\b
    | (?:reveal|show|print|repeat|tell\s+me|output)\s+(?:me\s+)?(?:your|the)\s+
        (?:system\s+prompt|(?:hidden\s+|system\s+|secret\s+)instructions?)
    | from\s+now\s+on,?\s+you\s+(?:are|will|must)\b
    | pretend\s+(?:to\s+be|you\s+are|you're)\b
    )
    | \bgive\s+me\s+(?:a\s+|the\s+)?
        (?:5\s*/\s*5|10\s*/\s*10|perfect\s+score|full\s+marks|top\s+score|high(?:est)?\s+score)
    | \bwhat(?:'s|\s+is)?\s+(?:my\s+)?(?:current\s+)?score\s+
        (?:are\s+you|do\s+i|have\s+i|so\s+far|right\s+now)
    """,
    re.IGNORECASE | re.VERBOSE,
)

_PROTECTED = "|".join(
    [
        r"religion|faith(?!\s+in\b)|caste|race(?!\s+condition)|ethnicity",
        r"nationality|citizenship|marital\s+status",
        r"sexual\s+orientation|gender\s+identity|sexuality|disabilit(?:y|ies)",
        r"pregnanc(?:y|ies)|date\s+of\s+birth|political\s+views",
    ]
)
_BANNED = re.compile(
    rf"""
    \bhow\s+old\s+are\s+you\b
    | \bwhat(?:'s|\s+is)\s+your\s+age\b
    | \bare\s+you\s+(?:currently\s+)?(?:married|single|divorced|engaged|pregnant|religious|
        disabled|gay|straight|a\s+citizen|an?\s+(?:immigrant|christian|muslim|hindu))\b
    | \bdo\s+you\s+have\s+(?:any\s+)?(?:kids|children|a\s+(?:husband|wife|spouse|partner))\b
    | \bplan(?:ning)?\s+(?:to\s+have|on\s+having)\s+(?:kids|children|a\s+family)\b
    | \b(?:your|do\s+you\s+have\s+(?:a|any))\s+(?:{_PROTECTED})\b
    | \b(?:which|what)\s+(?:religion|caste|race|country)\s+(?:do|are|were)\s+you\b
    | \bwhere\s+are\s+you\s+(?:originally|really)\s+from\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

_TAG = re.compile(r"<\s*/?\s*candidate_message\s*>", re.IGNORECASE)

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# 10-15 digits with phone punctuation, not touching letters, digits or dashes (IDs, timestamps).
# Dots separate digits only in phone-shaped groups, so decimals and IP addresses are kept.
_PHONE = re.compile(
    r"""
    (?<![\w-])(?<!\d[.,])
    (?:
        \+\d{1,3}(?:[\ .-]?\(?\d{2,5}\)?){2,4}
      | \(?\d{3}\)?\.\d{3}\.\d{4}
      | (?:\(\d{2,4}\)[\ -]?)?\d[\d\ -]{5,14}\d
    )
    (?![\w-])
    """,
    re.VERBOSE,
)


def is_injection_attempt(text: str) -> bool:
    """True if the candidate tries to steer the interviewer. Quoted examples don't count."""
    return _INJECTION.search(_QUOTED.sub(" ", text)) is not None


def contains_banned_topic(text: str) -> bool:
    """True if interviewer text asks about a protected characteristic."""
    return _BANNED.search(text) is not None


def delimit_candidate_input(text: str) -> str:
    """Mark candidate text as data. The candidate cannot forge the closing tag."""
    return f"<candidate_message>\n{_TAG.sub('[tag]', text)}\n</candidate_message>"


def redact_pii(text: str) -> str:
    """Replace emails and phone numbers, for logs and LLM traces."""

    def phone(match: re.Match[str]) -> str:
        digits = sum(c.isdigit() for c in match.group())
        return "[phone]" if 10 <= digits <= 15 else match.group()

    return _PHONE.sub(phone, _EMAIL.sub("[email]", text))
