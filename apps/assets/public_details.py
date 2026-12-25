import re

from .operator_review import get_public_operator_details


def _destination(value):
    # A query or fragment may identify a distinct contact form on the same page.
    value = value or ""
    return value if "?" in value or "#" in value else value.rstrip("/")


def _dial_number(phone):
    # Keep extensions and menu instructions in the displayed text, not the dial string.
    number = re.sub(r"\s*(?:ext(?:ension)?\.?|x|option)\s*[0-9]+$", "", phone.strip(), flags=re.I)
    number = re.sub(r"\s+", "", number)
    if re.fullmatch(r"\+?[0-9().-]+", number) and 7 <= sum(c.isdigit() for c in number) <= 15:
        return number
    return ""


def public_contact_details(asset, operator_details=None):
    details = (get_public_operator_details(asset) if operator_details is None else operator_details)
    fields = ("text", "email", "phone", "url")
    supplied = any(details.get(f"contact_{field}") for field in fields)
    contact = {
        "operator_provided": supplied,
        **{field: details.get(f"contact_{field}", "") if supplied
           else getattr(asset, f"contact_{field}") for field in fields},
    }
    contact["dial_number"] = _dial_number(contact["phone"] or "")
    url = contact["url"]
    contact["separate_url"] = bool(url and _destination(url) != _destination(asset.website_url))
    return contact
