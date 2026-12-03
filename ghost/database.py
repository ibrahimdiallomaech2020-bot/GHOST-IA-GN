"""Stockage persistant des comptes et conversations de GHOST IA.

La connexion réelle est fournie par DATABASE_URL (PostgreSQL en production).
Les tests peuvent injecter une base SQLite temporaire.
"""

import os
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker


def _database_url(value: str | None = None) -> str:
    url = (value or os.getenv("DATABASE_URL") or "").strip()
    if not url:
        raise RuntimeError(
            "DATABASE_URL absente. Configure une base PostgreSQL avant d'activer "
            "la sauvegarde des conversations."
        )
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), default="Nouvelle conversation", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True, nullable=False)
    user: Mapped[User] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at"
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    conversation: Mapped[Conversation] = relationship(back_populates="messages")


class ConversationStore:
    """Accès aux données avec contrôle systématique de propriété."""

    def __init__(self, database_url: str | None = None):
        url = _database_url(database_url)
        options = {"check_same_thread": False} if url.startswith("sqlite") else {}
        self.engine = create_engine(url, pool_pre_ping=True, connect_args=options)
        self.sessions = sessionmaker(bind=self.engine, expire_on_commit=False)

    def initialize(self) -> None:
        Base.metadata.create_all(self.engine)

    def create_user(self, email: str, password_hash: str) -> str:
        normalized = email.strip().lower()
        if not normalized or not password_hash:
            raise ValueError("Adresse e-mail et mot de passe requis.")
        with self.sessions.begin() as session:
            if session.scalar(select(User).where(User.email == normalized)):
                raise ValueError("Cette adresse e-mail est déjà utilisée.")
            user = User(email=normalized, password_hash=password_hash)
            session.add(user)
            session.flush()
            return user.id

    def create_conversation(self, user_id: str, title: str = "Nouvelle conversation") -> str:
        with self.sessions.begin() as session:
            if session.get(User, user_id) is None:
                raise ValueError("Utilisateur introuvable.")
            conversation = Conversation(user_id=user_id, title=title[:200])
            session.add(conversation)
            session.flush()
            return conversation.id

    def add_message(self, user_id: str, conversation_id: str, role: str, content: str) -> str:
        if role not in ("user", "assistant") or not content.strip():
            raise ValueError("Message ou rôle invalide.")
        with self.sessions.begin() as session:
            conversation = session.scalar(
                select(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
            )
            if conversation is None:
                raise LookupError("Conversation introuvable.")
            message = Message(conversation_id=conversation_id, role=role, content=content)
            conversation.updated_at = _now()
            if conversation.title == "Nouvelle conversation" and role == "user":
                conversation.title = content.strip().replace("\n", " ")[:60]
            session.add(message)
            session.flush()
            return message.id

    def list_conversations(self, user_id: str) -> list[dict]:
        with self.sessions() as session:
            rows = session.scalars(
                select(Conversation)
                .where(Conversation.user_id == user_id)
                .order_by(Conversation.updated_at.desc())
            ).all()
            return [
                {"id": row.id, "title": row.title, "created_at": row.created_at, "updated_at": row.updated_at}
                for row in rows
            ]

    def get_messages(self, user_id: str, conversation_id: str) -> list[dict]:
        with self.sessions() as session:
            conversation = session.scalar(
                select(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
            )
            if conversation is None:
                raise LookupError("Conversation introuvable.")
            return [
                {"role": item.role, "content": item.content}
                for item in conversation.messages
            ]

    def delete_conversation(self, user_id: str, conversation_id: str) -> None:
        with self.sessions.begin() as session:
            conversation = session.scalar(
                select(Conversation).where(
                    Conversation.id == conversation_id,
                    Conversation.user_id == user_id,
                )
            )
            if conversation is None:
                raise LookupError("Conversation introuvable.")
            session.delete(conversation)

    def close(self) -> None:
        self.engine.dispose()
