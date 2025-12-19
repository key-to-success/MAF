# models.py

import os
from datetime import datetime
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Text,
    DateTime,
    Integer,
    Float,
    ForeignKey
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

# ==========================================================
# DATABASE CONFIG
# ==========================================================

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./conversations.db")

# SQLite requires special threading config
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
else:
    engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()

# ==========================================================
# USER MODEL (NEW)
# ==========================================================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)

    def verify_password(self, password: str):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User username={self.username}>"

# ==========================================================
# CONVERSATION MODEL
# ==========================================================

class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id = Column(String, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    title = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User")

    messages = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )

    summaries = relationship(
        "ConversationSummary",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Conversation id={self.conversation_id} user_id={self.user_id}>"

# ==========================================================
# MESSAGE MODEL
# ==========================================================

class Message(Base):
    __tablename__ = "messages"

    message_id = Column(String, primary_key=True, index=True)
    conversation_id = Column(String, ForeignKey("conversations.conversation_id"), index=True)
    role = Column(String)  # user / assistant
    content = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    token_count = Column(Integer, default=0)

    conversation = relationship("Conversation", back_populates="messages")

    embedding = relationship(
        "MessageEmbedding",
        back_populates="message",
        uselist=False,
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Message id={self.message_id} role={self.role}>"

# ==========================================================
# MESSAGE EMBEDDING MODEL
# ==========================================================

class MessageEmbedding(Base):
    __tablename__ = "message_embeddings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(String, ForeignKey("messages.message_id"), unique=True, index=True)
    embedding = Column(Text)

    message = relationship("Message", back_populates="embedding")

    def __repr__(self):
        return f"<Embedding message_id={self.message_id}>"

# ==========================================================
# CONVERSATION SUMMARY MODEL
# ==========================================================

class ConversationSummary(Base):
    __tablename__ = "conversation_summaries"

    id = Column(Integer, primary_key=True, autoincrement=True)
    conversation_id = Column(String, ForeignKey("conversations.conversation_id"), index=True)

    message_range_start = Column(Integer)
    message_range_end = Column(Integer)
    summary_text = Column(Text)

    created_at = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="summaries")

    def __repr__(self):
        return (
            f"<Summary conversation={self.conversation_id} "
            f"range={self.message_range_start}-{self.message_range_end}>"
        )

# ==========================================================
# INITIALIZATION HELPERS
# ==========================================================

def init_db():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    # Create default admin user
    existing = db.query(User).filter_by(username="admin").first()
    if not existing:
        user = User(
            username="admin",
            password_hash=generate_password_hash("admin123")
        )
        db.add(user)
        db.commit()
        print("Created default user: admin / admin123")

    db.close()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
