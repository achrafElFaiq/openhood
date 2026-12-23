from ..database import SessionLocal
from ..models import AuditEntry


def record(text: str) -> None:
    with SessionLocal.begin() as session:
        session.add(AuditEntry(text=text))
