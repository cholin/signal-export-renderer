from datetime import datetime
from typing import Optional
from contextlib import contextmanager

from sqlalchemy import create_engine, func, select, Table, Column, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Session, DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase):
    pass

class Recipient(Base):
    __tablename__ = "recipient"
    __mapper_args__ = {"polymorphic_on": "type", "polymorphic_identity": "recipient"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String, index=True)

    chat: Mapped[Optional["Chat"]] = relationship(back_populates="recipient")


group_member = Table(
    "group_member",
    Base.metadata,
    Column("contact_id", ForeignKey("contact.id"), primary_key=True),
    Column("group_id", ForeignKey("group.id"), primary_key=True),
)

class Contact(Recipient):
    __tablename__ = "contact"
    __mapper_args__ = {"polymorphic_identity": "contact"}

    id: Mapped[int] = mapped_column(ForeignKey("recipient.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String)
    type: Mapped[str] = mapped_column(String, index=True)

    is_self: Mapped[bool] = mapped_column(default=False)

    # aci = access control identity
    aci: Mapped[Optional[str]] = mapped_column(String)
    # pni = phone number identity
    pni: Mapped[Optional[str]] = mapped_column(String)

    groups: Mapped[Optional[list["Group"]]] = relationship(secondary=group_member, back_populates="members")
    messages: Mapped[list["Message"]] = relationship(back_populates="author")
    reactions: Mapped[list["Reaction"]] = relationship(back_populates="author")


class Group(Recipient):
    __tablename__ = "group"
    __mapper_args__ = {"polymorphic_identity": "group"}

    id: Mapped[int] = mapped_column(ForeignKey("recipient.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String)

    members: Mapped[list[Contact]] = relationship(secondary=group_member, back_populates="groups")

class Chat(Base):
    __tablename__ = "chat"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("recipient.id"))
    recipient: Mapped["Recipient"] = relationship(back_populates="chat")
    messages: Mapped[list["Message"]] = relationship(back_populates="chat")


class Message(Base):
    __tablename__ = "message"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    text: Mapped[str] = mapped_column(String, nullable=True)
    date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    outgoing: Mapped[bool] = mapped_column(default=False)

    chat_id: Mapped[int] = mapped_column(ForeignKey("chat.id"))
    chat: Mapped["Chat"] = relationship(back_populates="messages")

    author_id: Mapped[int] = mapped_column(ForeignKey("recipient.id"))
    author: Mapped["Contact"] = relationship(back_populates="messages")

    attachments: Mapped[list[Attachment]] = relationship(back_populates="message")
    reactions: Mapped[list[Reaction]] = relationship(back_populates="message")

class Attachment(Base):
    __tablename__ = "attachment"
    message_id: Mapped[int] = mapped_column(ForeignKey("message.id"), primary_key=True)
    message: Mapped[Message] = relationship(back_populates="attachments")
    mime: Mapped[str] = mapped_column(String)
    path: Mapped[str] = mapped_column(String, primary_key=True)

class Reaction(Base):
    __tablename__ = "reaction"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    emoji: Mapped[str] = mapped_column(String)
    message_id: Mapped[int] = mapped_column(ForeignKey("message.id"))
    message: Mapped[Message] = relationship(back_populates="reactions")
    author_id: Mapped[int] = mapped_column(ForeignKey("recipient.id"))
    author: Mapped["Contact"] = relationship(back_populates="reactions")
    date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

engine = create_engine("sqlite:///chat.db")
Base.metadata.create_all(engine)

@contextmanager
def get_db():
    with Session(engine) as session:
        yield session

def get_chats():
    with Session(engine) as session:
        stmt = select(Chat)
        for chat in session.scalars(stmt).all():
            yield chat
