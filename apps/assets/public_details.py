from .operator_review import get_public_operator_details


def _destination(value):
    # A query or fragment may identify a distinct contact form on the same page.
    value = value or ""
    return value if "?" in value or "#" in value else value.rstrip("/")


def public_contact_details(asset, operator_details=None):
    details = (get_public_operator_details(asset) if operator_details is None else operator_details)
    fields = ("text", "email", "phone", "url")
    supplied = any(details.get(f"contact_{field}") for field in fields)
    contact = {
        "operator_provided": supplied,
        **{field: details.get(f"contact_{field}", "") if supplied
           else getattr(asset, f"contact_{field}") for field in fields},
    }
    url = contact["url"]
    contact["separate_url"] = bool(url and _destination(url) != _destination(asset.website_url))
    return contact
