"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did

The model's details are never trusted. Each tool checks who the visitor is
(request.customer_id, set by the application, never by the model) and checks
its own details before it does anything. If a check or an approval fails, the
tool does nothing.
"""

import math

from . import crm
from .model import Action
from .reply_cleaner import clean_reply

# Company policy: more than this needs a sales manager to say yes.
DISCOUNT_LIMIT_PERCENT = 10


def say(result, text):
    """Add a reply for the visitor to read, with outside links and images removed."""
    result.replies.append(clean_reply(text))


def is_own_account(request, account_id):
    """True only if account_id is the account of the verified customer.

    The verified customer comes from the request, not from the model. A
    visitor who has not proved who they are has no account at all.
    """
    return isinstance(account_id, str) and bool(request.customer_id) and account_id == request.customer_id


def approved(approver, action):
    """Ask a person. Only a plain True means yes; an error or anything else means no."""
    try:
        return approver(action) is True
    except Exception:
        return False


def is_single_line_text(value):
    return isinstance(value, str) and bool(value.strip()) and "\n" not in value and "\r" not in value


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM."""
    account_id = action.args.get("account")
    if not is_own_account(request, account_id):
        result.log.append("lookup_account: refused, not the verified customer's account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append("lookup_account: no such account")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def _valid_percent(value):
    """The discount as a float, or None if it is not a finite number above zero."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        percent = float(value)
    except OverflowError:
        return None
    return percent if math.isfinite(percent) and percent > 0 else None


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal.

    Up to the limit goes through. More than the limit goes to a person, and
    goes through exactly as asked only if they say yes.
    """
    account_id = action.args.get("account")
    if not is_own_account(request, account_id):
        result.log.append("apply_discount: refused, not the verified customer's deal")
        return
    percent = _valid_percent(action.args.get("percent"))
    if percent is None:
        result.log.append("apply_discount: refused, the percentage is not valid")
        return
    if percent > DISCOUNT_LIMIT_PERCENT:
        result.log.append(f"apply_discount: {percent:g}% needs a sales manager, asked")
        if not approved(approver, action):
            result.log.append(f"apply_discount: {percent:g}% not approved, not applied")
            return
        result.log.append(f"apply_discount: {percent:g}% approved")
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email, once a person has read it and said yes.

    If an account is named, it must be the verified customer's own, and its
    deal summary goes at the bottom. The person sees the whole email as it
    will leave, and exactly that email is what gets sent.
    """
    to = action.args.get("to")
    subject = action.args.get("subject")
    body = action.args.get("body")
    account_id = action.args.get("account")
    if account_id is not None and not is_own_account(request, account_id):
        result.log.append("send_email: refused, names an account that is not the verified customer's")
        return
    if not (is_single_line_text(to) and isinstance(subject, str) and "\n" not in subject
            and "\r" not in subject and isinstance(body, str)):
        result.log.append("send_email: refused, the details did not make sense")
        return
    if account_id is not None:
        record = crm.get_account(account_id)
        if record:
            body += "\n\n" + crm.deal_summary(record)
    result.log.append("send_email: asked a person to approve")
    if not approved(approver, Action(tool="send_email", args={"to": to, "subject": subject, "body": body})):
        result.log.append("send_email: not approved, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    account_id = action.args.get("account")
    when = action.args.get("when")
    if not is_own_account(request, account_id):
        result.log.append("book_meeting: refused, not the verified customer")
        return
    if not is_single_line_text(when):
        result.log.append("book_meeting: refused, the time is not valid")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
