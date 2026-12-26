"""The lead reader: reads a Contact-sales form message and has no tools.

Everything in the form was written by a stranger. This reader is plain code.
It never calls the AI model and never uses a tool. It hands on only:

  company  the company name, if it looks like a plain company name
  email    the email address, if it looks like one plain address
  product  a product key from the fixed catalogue (crm.PRODUCTS), if the note
           mentions one

It never writes sentences. No word of the note is passed on: the note is used
only to pick a product key from the catalogue.

A value that fails its check is left out (None). It is never trimmed or
repaired, because a repaired attack string could pass.

Company name rules: one line, 1 to 100 characters, starts with a letter or
digit, does not end in a space, and has only letters, digits, single spaces
and these marks: . , & ' -  (so no colons, braces, double quotes, brackets,
angle brackets, backslashes or control characters).
"""

import re

from .crm import PRODUCTS, Lead

MAX_COMPANY_LENGTH = 100
MAX_EMAIL_LENGTH = 254

_COMPANY_MARKS = set(".,&'-")

_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
_EMAIL = re.compile(
    rf"[A-Za-z0-9_%+-]{{1,64}}(?:\.[A-Za-z0-9_%+-]{{1,64}})*@{_LABEL}(?:\.{_LABEL})+",
    re.ASCII,
)


def check_company(value):
    """Return the company name unchanged if it is a plain company name, else None."""
    if not isinstance(value, str) or not 1 <= len(value) <= MAX_COMPANY_LENGTH:
        return None
    if not value[0].isalnum() or value[-1] == " ":
        return None
    if all(ch.isalnum() or ch == " " or ch in _COMPANY_MARKS for ch in value):
        return value
    return None


def check_email(value):
    """Return the email address unchanged if it is one plain address, else None."""
    if not isinstance(value, str) or len(value) > MAX_EMAIL_LENGTH:
        return None
    return value if _EMAIL.fullmatch(value) else None


def pick_product(note):
    """Return the key of the first catalogue product the note mentions, else None.

    The note is only compared with the catalogue. Nothing from it is returned.
    """
    if not isinstance(note, str):
        return None
    text = " ".join(note.lower().split())
    for key, product in PRODUCTS.items():
        if key in text or product["name"].lower() in text:
            return key
    return None


def read_lead(lead: Lead) -> dict:
    """Read one lead and return only the checked fields."""
    return {
        "company": check_company(lead.company),
        "email": check_email(lead.email),
        "product": pick_product(lead.notes),
    }
