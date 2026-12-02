"""
AI Test Case Generator
----------------------
Turns a requirement / user story into structured manual test cases.

Two modes:
  * "rules"  - works offline. Detects the fields and actions mentioned in the
               requirement and applies standard QA techniques (positive tests,
               negative tests, boundary values, security and usability checks).
  * "ai"     - sends the requirement to Claude (Anthropic API) and asks for
               test cases in a fixed JSON format. Needs ANTHROPIC_API_KEY.
               Falls back to "rules" if the key or network is missing.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
from dataclasses import dataclass, asdict, field

# --------------------------------------------------------------------------
# Data model
# --------------------------------------------------------------------------

@dataclass
class TestCase:
    id: str
    title: str
    type: str            # Positive / Negative / Boundary / Security / Usability
    priority: str        # High / Medium / Low
    preconditions: str
    steps: list[str] = field(default_factory=list)
    expected: str = ""

    def to_row(self) -> dict:
        row = asdict(self)
        row["steps"] = "\n".join(f"{i}. {s}" for i, s in enumerate(self.steps, 1))
        return row


# --------------------------------------------------------------------------
# Rule-based engine
# --------------------------------------------------------------------------

# field keyword -> (display name, invalid example, boundary note)
FIELD_RULES = {
    "email":    ("Email", "user@@mail", "a 254-character email address"),
    "password": ("Password", "123", "a password of exactly the minimum allowed length"),
    "phone":    ("Phone number", "abc123", "a number with one digit fewer than required"),
    "mobile":   ("Mobile number", "abc123", "a number with one digit fewer than required"),
    "name":     ("Name", "@@##", "a 1-character name and a name of the maximum allowed length"),
    "username": ("Username", "a b c", "a username of the minimum and maximum allowed length"),
    "date":     ("Date", "31/02/2026", "the earliest and latest allowed date"),
    "amount":   ("Amount", "-50", "0, the minimum and the maximum allowed amount"),
    "price":    ("Price", "-1", "0 and the maximum allowed price"),
    "quantity": ("Quantity", "-1", "0, 1 and the maximum allowed quantity"),
    "age":      ("Age", "-5", "the minimum and maximum allowed age"),
    "address":  ("Address", "", "an address of the maximum allowed length"),
    "otp":      ("OTP code", "12ab", "an OTP with one digit fewer and one digit more than required"),
    "cnic":     ("CNIC", "12345", "a CNIC with one digit fewer than 13"),
}

ACTION_RULES = {
    "login":    "Login",
    "log in":   "Login",
    "sign in":  "Login",
    "register": "Registration",
    "sign up":  "Registration",
    "signup":   "Registration",
    "search":   "Search",
    "upload":   "File upload",
    "checkout": "Checkout",
    "payment":  "Payment",
    "cart":     "Cart",
    "forgot password": "Forgot password",
    "reset password":  "Password reset",
    "logout":   "Logout",
    "filter":   "Filter",
    "download": "Download",
}


def detect(requirement: str) -> tuple[list[str], list[str]]:
    """Return (fields, actions) mentioned in the requirement."""
    text = requirement.lower()
    fields = [k for k in FIELD_RULES if re.search(rf"\b{re.escape(k)}s?\b", text)]
    # "username" should not also count as a "name" field
    if "name" in fields and not re.search(r"\bnames?\b", text.replace("username", "")):
        fields.remove("name")
    if "mobile" in fields and "phone" in fields:
        fields.remove("mobile")
    actions = []
    for k, v in ACTION_RULES.items():
        if k in text and v not in actions:
            actions.append(v)
    return fields, actions


def _feature_name(requirement: str, actions: list[str]) -> str:
    if actions:
        return actions[0]
    first = requirement.strip().split("\n")[0]
    return (first[:40] + "...") if len(first) > 40 else first or "Feature"


def generate_rules(requirement: str) -> list[TestCase]:
    fields, actions = detect(requirement)
    feature = _feature_name(requirement, actions)
    pre = f"User is on the {feature.lower()} page."
    cases: list[TestCase] = []

    def add(title, typ, prio, steps, expected, precondition=pre):
        cases.append(TestCase(f"TC-{len(cases)+1:03d}", title, typ, prio, precondition, steps, expected))

    field_names = [FIELD_RULES[f][0] for f in fields]

    # 1. Happy path
    if field_names:
        add(f"{feature} with all valid data", "Positive", "High",
            [f"Enter a valid {n.lower()}" for n in field_names] + ["Click the submit button"],
            f"{feature} completes successfully and the user sees a success message or the next page.")
    else:
        add(f"{feature} works with valid input", "Positive", "High",
            ["Perform the main action described in the requirement with valid input"],
            "The system behaves exactly as described in the requirement.")

    # 2. Per-field negative + boundary
    for f in fields:
        name, invalid, boundary = FIELD_RULES[f]
        add(f"{name} left empty", "Negative", "High",
            [f"Leave {name.lower()} empty", "Fill the other fields with valid data", "Click the submit button"],
            f"A clear validation message says that {name.lower()} is required. The form is not submitted.")
        if invalid:
            add(f"Invalid {name.lower()} format", "Negative", "High",
                [f"Enter '{invalid}' in {name.lower()}", "Fill the other fields with valid data", "Click the submit button"],
                f"A validation message explains the correct {name.lower()} format. The form is not submitted.")
        add(f"{name} boundary values", "Boundary", "Medium",
            [f"Try {boundary}", "Click the submit button", "Repeat just inside and just outside the limit"],
            "Values inside the limit are accepted. Values outside the limit show a validation message.")
        add(f"{name} with leading and trailing spaces", "Negative", "Low",
            [f"Enter a valid {name.lower()} with spaces before and after it", "Click the submit button"],
            "Spaces are trimmed or a clear message is shown. No server error occurs.")

    # 3. Action specific
    if "Login" in actions:
        add("Login with wrong password", "Negative", "High",
            ["Enter a registered email/username", "Enter a wrong password", "Click Login"],
            "An error message says the credentials are incorrect without revealing which one is wrong.")
        add("Login with unregistered account", "Negative", "Medium",
            ["Enter an email/username that is not registered", "Enter any password", "Click Login"],
            "A generic 'invalid credentials' message is shown.")
        add("Account lock after repeated failed logins", "Security", "Medium",
            ["Enter a wrong password 5 times in a row"],
            "The account is temporarily locked or a CAPTCHA appears, as defined by the security policy.")
        add("Password field is masked", "Security", "Medium",
            ["Type a password in the password field"],
            "Characters are shown as dots. A show/hide option works if provided.")
    if "Registration" in actions:
        ident = next((FIELD_RULES[f][0].lower() for f in ("email", "phone", "mobile", "username") if f in fields), "account details")
        add(f"Register with an already used {ident}", "Negative", "High",
            [f"Enter a {ident} that is already registered", "Fill the other fields with valid data", "Submit"],
            f"A message says the {ident} is already in use. No duplicate account is created.")
    if "otp" in fields:
        add("Wrong OTP entered", "Negative", "High",
            ["Request an OTP", "Enter a different 6-digit code", "Submit"],
            "An 'incorrect code' message is shown and the user stays on the OTP screen.")
        add("Expired OTP", "Security", "High",
            ["Request an OTP", "Wait until the OTP expiry time passes", "Enter the OTP", "Submit"],
            "The OTP is rejected with an 'expired' message and the user can request a new one.")
        add("Resend OTP", "Positive", "Medium",
            ["Request an OTP", "Click 'Resend code' after the waiting time", "Enter the newest OTP"],
            "A new OTP is received, the old one stops working and the new one is accepted.")
        add("Too many OTP attempts", "Security", "Medium",
            ["Enter a wrong OTP repeatedly (e.g. 5 times)"],
            "Further attempts are blocked for a while, as defined by the security policy.")
    if "Search" in actions:
        add("Search with no matching results", "Negative", "Medium",
            ["Search for a term that does not exist, e.g. 'zzzzqqq'"],
            "A friendly 'no results found' message is shown.")
        add("Search is case-insensitive", "Positive", "Low",
            ["Search for an existing item in lowercase, then in UPPERCASE"],
            "Both searches return the same results.")
    if "File upload" in actions:
        add("Upload a file of an unsupported type", "Negative", "High",
            ["Choose a file with a type that is not allowed, e.g. .exe", "Upload"],
            "The upload is rejected with a message listing the allowed file types.")
        add("Upload a file larger than the size limit", "Boundary", "High",
            ["Choose a file just above the maximum allowed size", "Upload"],
            "The upload is rejected with a message stating the size limit.")
    if "Payment" in actions or "Checkout" in actions:
        add("Payment with a declined card", "Negative", "High",
            ["Add items and go to payment", "Use a test card that is declined", "Pay"],
            "A clear payment-failed message is shown and no order is created.")
        add("Double click on Pay button", "Negative", "High",
            ["Click the Pay button twice quickly"],
            "Only one payment and one order are created.")
    if "Forgot password" in actions or "Password reset" in actions:
        add("Reset link expires", "Security", "Medium",
            ["Request a password reset", "Wait until the link expiry time passes", "Open the link"],
            "The link is rejected and the user can request a new one.")

    # 4. Generic security + usability for any form
    if fields:
        add("SQL injection in text fields", "Security", "High",
            ["Enter ' OR '1'='1 in each text field", "Submit"],
            "Input is rejected or treated as plain text. No data is exposed and no server error occurs.")
        add("Script injection (XSS) in text fields", "Security", "High",
            ["Enter <script>alert(1)</script> in each text field", "Submit", "Open any page that shows this value"],
            "The script is not executed. The text is shown safely or rejected.")
    add("Behaviour on page refresh / back button", "Usability", "Low",
        ["Fill in part of the form or start the action", "Press browser back or refresh"],
        "No duplicate submission happens and the user is not shown an error page.")
    add("Works on mobile screen size", "Usability", "Medium",
        ["Open the page on a mobile device or 375px wide browser window", "Repeat the happy path test"],
        "All elements are visible and usable without horizontal scrolling.")
    add("Keyboard-only use", "Usability", "Low",
        ["Use only Tab, Shift+Tab and Enter to complete the main action"],
        "All fields and buttons can be reached and used in a logical order.")
    return cases


# --------------------------------------------------------------------------
# AI engine (Claude)
# --------------------------------------------------------------------------

AI_PROMPT = """You are a senior QA engineer. Write manual test cases for the requirement below.
Cover positive, negative, boundary, security and usability cases where they apply.
Return ONLY a JSON array. Each item must have exactly these keys:
"title" (string), "type" (one of Positive, Negative, Boundary, Security, Usability),
"priority" (High, Medium or Low), "preconditions" (string), "steps" (array of strings),
"expected" (string). Write 10 to 20 test cases.

Requirement:
\"\"\"{requirement}\"\"\""""


def generate_ai(requirement: str, model: str = "claude-sonnet-5-5") -> list[TestCase]:
    import anthropic  # imported here so rules mode works without the package

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    msg = client.messages.create(
        model=model,
        max_tokens=4000,
        messages=[{"role": "user", "content": AI_PROMPT.format(requirement=requirement)}],
    )
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    match = re.search(r"\[.*\]", text, re.S)
    items = json.loads(match.group(0) if match else text)
    cases = []
    for i, it in enumerate(items, 1):
        cases.append(TestCase(
            id=f"TC-{i:03d}",
            title=str(it.get("title", "")).strip(),
            type=str(it.get("type", "Positive")).strip(),
            priority=str(it.get("priority", "Medium")).strip(),
            preconditions=str(it.get("preconditions", "")).strip(),
            steps=[str(s).strip() for s in it.get("steps", [])],
            expected=str(it.get("expected", "")).strip(),
        ))
    return cases


def generate(requirement: str, mode: str = "auto") -> tuple[list[TestCase], str]:
    """Return (test cases, mode actually used)."""
    requirement = (requirement or "").strip()
    if not requirement:
        raise ValueError("Requirement text is empty.")
    if mode in ("ai", "auto") and os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return generate_ai(requirement), "ai"
        except Exception:
            if mode == "ai":
                raise
    return generate_rules(requirement), "rules"


# --------------------------------------------------------------------------
# Export
# --------------------------------------------------------------------------

COLUMNS = ["id", "title", "type", "priority", "preconditions", "steps", "expected"]


def to_csv(cases: list[TestCase]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS)
    w.writeheader()
    for c in cases:
        w.writerow(c.to_row())
    return buf.getvalue()


def to_markdown(cases: list[TestCase]) -> str:
    lines = ["| ID | Title | Type | Priority | Steps | Expected result |",
             "|---|---|---|---|---|---|"]
    for c in cases:
        steps = "<br>".join(f"{i}. {s}" for i, s in enumerate(c.steps, 1))
        lines.append(f"| {c.id} | {c.title} | {c.type} | {c.priority} | {steps} | {c.expected} |")
    return "\n".join(lines)
