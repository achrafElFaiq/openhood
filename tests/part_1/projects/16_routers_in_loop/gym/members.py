from gym.database import db


def search(name: str) -> list[dict]:
    return list(db.members.find({"name": {"$regex": name}}, {"_id": 0}))


def register(name: str, plan: str) -> dict:
    member = {"name": name, "plan": normalise(plan)}
    db.members.insert_one(dict(member))
    return member


def normalise(plan: str) -> str:
    return plan.strip().lower()
