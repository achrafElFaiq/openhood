from sqlalchemy import String, create_engine, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import StaticPool

engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})


class Base(DeclarativeBase):
    pass


class Fee(Base):
    __tablename__ = "fees"

    id: Mapped[int] = mapped_column(primary_key=True)
    member: Mapped[str] = mapped_column(String(80))
    cents: Mapped[int]


Base.metadata.create_all(engine)


def charge(member: str, cents: int) -> None:
    with Session(engine) as session:
        session.add(Fee(member=member, cents=cents))
        session.commit()


def balance(member: str) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.sum(Fee.cents)).where(Fee.member == member)) or 0
