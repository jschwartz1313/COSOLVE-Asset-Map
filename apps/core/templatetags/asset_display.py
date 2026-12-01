from django import template

from apps.assets.manufacturing import compare_manufacturing
from apps.assets.testing import access_labels

register = template.Library()


@register.simple_tag
def directory_fact(asset):
    if asset.activity_status == asset.ActivityStatus.HISTORICAL:
        return None
    access = access_labels(asset)
    if 0 < len(access) <= 2:
        return {"label": "Test access", "value": "; ".join(access)}

    summary = asset.short_description.casefold()
    manufacturing = compare_manufacturing(asset, {})
    for key, label in (("process_labels", "Manufacturing"), ("service_mode_labels", "Service")):
        for value in manufacturing[key]:
            if value.casefold() not in summary:
                return {"label": label, "value": value}
    return None
