

# from sqlalchemy import (
#     create_engine,
#     Column,
#     String,
#     Text,
#     DateTime,
#     Integer,
#     Float,
#     ForeignKey
# )
# from sqlalchemy.orm import declarative_base, sessionmaker, relationship
# from datetime import datetime
# import os
# from dotenv import load_dotenv

# load_dotenv()

# # ==========================================================
# # DATABASE CONFIG
# # ==========================================================

# DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./conversations.db")

# # Detect if SQLite → enable special threading flag
# if DATABASE_URL.startswith("sqlite"):
#     engine = create_engine(
#         DATABASE_URL,
#         connect_args={"check_same_thread": False}
#     )
# else:
#     engine = create_engine(DATABASE_URL)


# SessionLocal = sessionmaker(
#     autocommit=False,
#     autoflush=False,
#     bind=engine
# )

# Base = declarative_base()


# # ==========================================================
# # TABLE DEFINITIONS
# # ==========================================================

# class Conversation(Base):
#     __tablename__ = "conversations"

#     conversation_id = Column(String, primary_key=True, index=True)
#     user_id = Column(String, index=True)
#     title = Column(String, nullable=True)

#     created_at = Column(DateTime, default=datetime.utcnow)
#     updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

#     messages = relationship(
#         "Message",
#         back_populates="conversation",
#         cascade="all, delete-orphan"
#     )

#     summaries = relationship(
#         "ConversationSummary",
#         back_populates="conversation",
#         cascade="all, delete-orphan"
#     )

#     def __repr__(self):
#         return f"<Conversation id={self.conversation_id} user={self.user_id} updated={self.updated_at}>"


# class Message(Base):
#     __tablename__ = "messages"

#     message_id = Column(String, primary_key=True, index=True)
#     conversation_id = Column(String, ForeignKey("conversations.conversation_id"), index=True)
#     role = Column(String)  # user / assistant / system
#     content = Column(Text)
#     timestamp = Column(DateTime, default=datetime.utcnow, index=True)

#     token_count = Column(Integer, default=0)

#     conversation = relationship("Conversation", back_populates="messages")

#     embedding = relationship(
#         "MessageEmbedding",
#         back_populates="message",
#         uselist=False,
#         cascade="all, delete-orphan"
#     )

#     def __repr__(self):
#         return f"<Message id={self.message_id} role={self.role} tokens={self.token_count}>"


# class MessageEmbedding(Base):
#     __tablename__ = "message_embeddings"

#     id = Column(Integer, primary_key=True, autoincrement=True)
#     message_id = Column(String, ForeignKey("messages.message_id"), unique=True, index=True)
#     embedding = Column(Text)  # JSON string of float list

#     message = relationship("Message", back_populates="embedding")

#     def __repr__(self):
#         return f"<Embedding message_id={self.message_id}>"


# class ConversationSummary(Base):
#     __tablename__ = "conversation_summaries"

#     id = Column(Integer, primary_key=True, autoincrement=True)
#     conversation_id = Column(String, ForeignKey("conversations.conversation_id"), index=True)

#     message_range_start = Column(Integer)
#     message_range_end = Column(Integer)
#     summary_text = Column(Text)

#     created_at = Column(DateTime, default=datetime.utcnow)

#     conversation = relationship("Conversation", back_populates="summaries")

#     def __repr__(self):
#         return f"<Summary conversation_id={self.conversation_id} range={self.message_range_start}-{self.message_range_end}>"
    
# from werkzeug.security import generate_password_hash, check_password_hash


# class User(Base):
#     __tablename__ = "users"

#     id = Column(Integer, primary_key=True, autoincrement=True)
#     username = Column(String, unique=True, index=True, nullable=False)
#     password_hash = Column(String, nullable=False)

#     def verify_password(self, password: str):
#         return check_password_hash(self.password_hash, password)



# # ==========================================================
# # INITIALIZATION HELPERS
# # ==========================================================

# # def init_db():
# #     """
# #     Initialize tables. Should be called at app startup.
# #     """
# #     Base.metadata.create_all(bind=engine)

# def init_db():
#     Base.metadata.create_all(bind=engine)

#     # Create default user
#     db = SessionLocal()
#     from models import User  # adjust import

#     default_user = db.query(User).filter_by(username="admin").first()
#     if not default_user:
#         user = User(
#             username="admin",
#             password_hash=generate_password_hash("admin123")
#         )
#         db.add(user)
#         db.commit()
#         print("Created default user: admin / admin123")

#     db.close()



# def get_db():
#     """
#     FastAPI dependency. Do NOT pass this to AgentService.
#     """
#     db = SessionLocal()
#     try:
#         yield db
#     finally:
#         db.close()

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
from datetime import datetime
import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()

# ==========================================================
# DATABASE CONFIG
# ==========================================================

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./conversations.db")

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
# TABLE DEFINITIONS
# ==========================================================

class User(Base):
    """User table - MUST be defined FIRST before Conversation"""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship: One user has many conversations
    conversations = relationship(
        "Conversation",
        back_populates="user",
        cascade="all, delete-orphan"
    )

    def __init__(self, username: str, password: str):
        self.username = username
        self.password_hash = generate_password_hash(password)

    def verify_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.username"), index=True, nullable=False)  # Fixed: Added ForeignKey
    title = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationship to User
    user = relationship("User", back_populates="conversations")

    # Relationship to Messages
    messages = relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )

    # Relationship to Summaries
    summaries = relationship(
        "ConversationSummary",
        back_populates="conversation",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Conversation id={self.conversation_id} user={self.user_id} updated={self.updated_at}>"


class Message(Base):
    __tablename__ = "messages"

    message_id = Column(String, primary_key=True, index=True)
    conversation_id = Column(String, ForeignKey("conversations.conversation_id"), index=True)
    role = Column(String)  # user / assistant / system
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
        return f"<Message id={self.message_id} role={self.role} tokens={self.token_count}>"


class MessageEmbedding(Base):
    __tablename__ = "message_embeddings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(String, ForeignKey("messages.message_id"), unique=True, index=True)
    embedding = Column(Text)  # JSON string of float list

    message = relationship("Message", back_populates="embedding")

    def __repr__(self):
        return f"<Embedding message_id={self.message_id}>"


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
        return f"<Summary conversation_id={self.conversation_id} range={self.message_range_start}-{self.message_range_end}>"


# ==========================================================
# INITIALIZATION HELPERS
# ==========================================================

def init_db():
    """Initialize database and create default user"""
    Base.metadata.create_all(bind=engine)

    # Create default user
    db = SessionLocal()
    try:
        default_user = db.query(User).filter_by(username="admin").first()
        if not default_user:
            user = User(username="admin", password="admin123")
            db.add(user)
            db.commit()
            print("✅ Created default user: admin / admin123")
        else:
            print("ℹ️  Default user already exists")
    except Exception as e:
        print(f"❌ Error creating default user: {e}")
        db.rollback()
    finally:
        db.close()


def get_db():
    """FastAPI dependency for database sessions"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
