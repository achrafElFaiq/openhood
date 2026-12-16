import httpx
from registry import register


@register("dispute.opened")
def on_dispute(data: dict) -> int:
    return httpx.post("http://disputes.test/cases", json=data).status_code
