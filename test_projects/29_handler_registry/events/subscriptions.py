from registry import EVENTS, register

PLANS: dict[str, str] = {}


@register("subscription.created")
@register("subscription.updated")
def on_change(data: dict) -> dict:
    previous = PLANS.get(data["customer"])
    PLANS[data["customer"]] = data["plan"]
    return {"from": previous, "to": data["plan"]}


def on_deleted(data: dict) -> dict:
    return {"from": PLANS.pop(data["customer"], None), "to": None}


EVENTS["subscription.deleted"] = on_deleted
