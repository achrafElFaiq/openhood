from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ApiClient(Base):
    __tablename__ = "api_clients"

    key: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]


class Contract(Base):
    __tablename__ = "contracts"

    id: Mapped[str] = mapped_column(primary_key=True)
    title: Mapped[str]
    document: Mapped[str]
    callback_url: Mapped[str | None]
    review: Mapped[str | None]
