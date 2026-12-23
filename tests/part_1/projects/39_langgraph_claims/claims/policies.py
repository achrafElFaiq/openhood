POLICIES = {
    "P-100": {"limit": 2000.0, "causes": ["water", "fire"]},
    "P-200": {"limit": 10000.0, "causes": ["water", "fire", "theft"]},
}


def find_policy(number: str) -> dict:
    return POLICIES.get(number, {"limit": 0.0, "causes": []})
