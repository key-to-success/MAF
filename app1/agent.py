import os
import uuid
import json
import asyncio
from datetime import datetime
from typing import Any, Sequence, List, Dict, Callable, Optional
from contextlib import asynccontextmanager

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from dotenv import load_dotenv

from database import Conversation, Message
from advanced_memory_manager import memory_manager

# Microsoft Agent Framework
from agent_framework.azure import AzureOpenAIChatClient
from agent_framework import ChatMessage, ChatMessageStoreProtocol

load_dotenv()

# Enable debug logging
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================
# SQLAlchemy-based ChatMessageStore for Microsoft Agent Memory
# ============================================================
class SQLAlchemyChatMessageStore(ChatMessageStoreProtocol):
    """
    This store persists LLM messages into your existing SQLAlchemy Message table.
    It is fully compatible with Microsoft Agent Framework's memory system.
    """

    def __init__(self, db_session: Session, thread_key: str, serialized_state: Any = None):
        self.db = db_session
        self.thread_key = thread_key
        self._closed = False

        if isinstance(serialized_state, dict):
            if "thread_key" in serialized_state:
                self.thread_key = serialized_state["thread_key"]

    async def add_messages(self, messages: Sequence[ChatMessage]) -> None:
        """Persist messages from this turn."""
        if self._closed:
            raise RuntimeError("Cannot add messages to closed store")
        
        try:
            for m in messages:
                msg_id = getattr(m, "id", None) or str(uuid.uuid4())
                timestamp = getattr(m, "timestamp", datetime.utcnow())
                
                # Extract content - handle different message structures
                content = ""
                if hasattr(m, "content"):
                    content = m.content
                elif hasattr(m, "text"):
                    content = m.text
                elif isinstance(m, dict):
                    content = m.get("content", "") or m.get("text", "")
                else:
                    # Try to convert to string
                    content = str(m)
                
                # Ensure content is a string
                if not isinstance(content, str):
                    content = str(content)
                
                # Extract role as string (handle Role enum)
                role = "assistant"  # default
                if hasattr(m, "role"):
                    role_val = m.role
                    # Handle Role enum - extract the string value
                    if hasattr(role_val, "value"):
                        role = str(role_val.value)
                    elif hasattr(role_val, "name"):
                        role = str(role_val.name).lower()
                    else:
                        role = str(role_val)
                
                # Safe token counting
                try:
                    token_count = memory_manager.count_tokens(content)
                except Exception as e:
                    print(f"Warning: Token counting failed: {e}")
                    token_count = len(content.split()) * 1.3  # Rough estimate

                db_msg = Message(
                    message_id=msg_id,
                    conversation_id=self.thread_key,
                    role=role,
                    content=content,
                    timestamp=timestamp,
                    token_count=int(token_count)
                )

                self.db.add(db_msg)

            self.db.commit()
        except SQLAlchemyError as e:
            self.db.rollback()
            raise RuntimeError(f"Failed to add messages: {e}")

    async def list_messages(self) -> List[ChatMessage]:
        """Loads entire conversation history for the thread."""
        try:
            rows = (
                self.db.query(Message)
                .filter(Message.conversation_id == self.thread_key)
                .order_by(Message.timestamp.asc())
                .all()
            )

            messages = []
            for r in rows:
                # Create ChatMessage - role should be string
                try:
                    # Try creating with all parameters
                    msg = ChatMessage(
                        role=str(r.role),  # Ensure string
                        content=r.content
                    )
                    # Try to set optional attributes
                    if hasattr(msg, 'id'):
                        msg.id = r.message_id
                    if hasattr(msg, 'timestamp'):
                        msg.timestamp = r.timestamp
                except Exception as e:
                    logger.warning(f"Error creating ChatMessage: {e}, trying simple version")
                    # Fallback to minimal version
                    msg = ChatMessage(role=str(r.role), content=r.content)
                
                messages.append(msg)
            
            return messages
            
        except SQLAlchemyError as e:
            print(f"Error listing messages: {e}")
            return []

    async def serialize(self, **kwargs: Any) -> Any:
        return {"thread_key": self.thread_key}

    async def update_from_state(self, serialized_store_state: Any, **kwargs: Any) -> None:
        if serialized_store_state and "thread_key" in serialized_store_state:
            self.thread_key = serialized_store_state["thread_key"]

    def close(self):
        """Close the database session."""
        if not self._closed:
            self.db.close()
            self._closed = True


# ============================================================
# AGENT SERVICE (MAIN MEMORY AGENT + SUMMARIZER AGENT)
# ============================================================
class AgentService:
    def __init__(self, db_factory: Callable[[], Session]):
        self.db_factory = db_factory
        self._locks = {}  # Conversation-level locks

        # Azure Agent Framework Client
        self.client = AzureOpenAIChatClient(
            endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
            deployment_name=os.getenv("AZURE_OPENAI_CHAT_DEPLOYMENT_NAME", "gpt-4.1-mini"),
            api_key=os.getenv("AZURE_OPENAI_API_KEY"),
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2025-01-01-preview")
        )

        # Summarizer agent (no memory store)
        self.summarizer_agent = self.client.create_agent(
            name="SummarizerAgent",
            instructions="You summarize conversations concisely in 2–3 sentences.",
            chat_message_store_factory=None
        )

        # Main Agent With Memory Store
        self.agent = self.client.create_agent(
            name="MemoryAgent",
            instructions=(
                "You are a helpful AI assistant with long-term memory. "
                "Use summaries, semantic memory, and conversation history. "
                "Always answer clearly and concisely."
                "You are a helpful AI assistant. "
                "When users ask you to CREATE code, websites, or documents, "
                "wrap your code in markdown code blocks like this:\n\n"
                "```html\n<your code here>\n```\n\n"
                "Supported types: html, javascript, python, css, json, sql"

            ),
            chat_message_store_factory=self.store_factory_builder()
        )

    def _get_conversation_lock(self, conversation_id: str) -> asyncio.Lock:
        """Get or create a lock for a specific conversation."""
        if conversation_id not in self._locks:
            self._locks[conversation_id] = asyncio.Lock()
        return self._locks[conversation_id]

    # ----------------------------------------------------------------------
    # Store Factory with Proper Session Management
    # ----------------------------------------------------------------------
    def store_factory_builder(self):
        """
        Microsoft Agent Framework sometimes calls:
            store_factory()
        and sometimes:
            store_factory(invocation_context)
        This version supports both and manages sessions properly.
        """
        stores = []  # Track stores for cleanup

        def factory(invocation_context=None, **kwargs):
            db = self.db_factory()

            # Extract thread_id
            thread_id = None

            if invocation_context:
                if hasattr(invocation_context, "thread_id"):
                    thread_id = invocation_context.thread_id
                elif isinstance(invocation_context, dict) and invocation_context.get("thread_id"):
                    thread_id = invocation_context["thread_id"]
                elif hasattr(invocation_context, "target"):
                    thread_id = invocation_context.target

            # If framework passed nothing → create thread id
            if not thread_id:
                thread_id = str(uuid.uuid4())

            # Serialized store state
            serialized_state = None
            if invocation_context:
                if isinstance(invocation_context, dict):
                    serialized_state = invocation_context.get("store_state")
                elif hasattr(invocation_context, "store_state"):
                    serialized_state = invocation_context.store_state

            store = SQLAlchemyChatMessageStore(
                db_session=db,
                thread_key=thread_id,
                serialized_state=serialized_state
            )
            
            stores.append(store)
            return store

        factory._stores = stores  # Attach for cleanup
        return factory

    # ============================================================
    # Conversation Helper Methods
    # ============================================================
    def create_conversation(self, db: Session, user_id: str, title: Optional[str] = None) -> str:
        """Create a new conversation with error handling."""
        try:
            conv_id = str(uuid.uuid4())
            conv = Conversation(
                conversation_id=conv_id,
                user_id=user_id,
                title=title or "New Conversation"
            )
            db.add(conv)
            db.commit()
            return conv_id
        except SQLAlchemyError as e:
            db.rollback()
            raise RuntimeError(f"Failed to create conversation: {e}")

    def get_user_conversations(self, db: Session, user_id: str) -> List[Dict]:
        """Get all conversations for a user."""
        try:
            rows = (
                db.query(Conversation)
                .filter(Conversation.user_id == user_id)
                .order_by(Conversation.updated_at.desc())
                .all()
            )

            return [
                {
                    "conversation_id": c.conversation_id,
                    "title": c.title,
                    "created_at": c.created_at.isoformat(),
                    "updated_at": c.updated_at.isoformat()
                }
                for c in rows
            ]
        except SQLAlchemyError as e:
            print(f"Error fetching conversations: {e}")
            return []

    def get_conversation_history(self, db: Session, conversation_id: str, limit: int = 50):
        """Get conversation history with error handling."""
        try:
            msgs = (
                db.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .order_by(Message.timestamp.asc())
                .limit(limit)
                .all()
            )
            return [
                {
                    "message_id": m.message_id,
                    "role": m.role,
                    "content": m.content,
                    "timestamp": m.timestamp.isoformat()
                }
                for m in msgs
            ]
        except SQLAlchemyError as e:
            print(f"Error fetching conversation history: {e}")
            return []

    # ============================================================
    # CORE: Process a User Message (Improved)
    # ============================================================
    async def process_message(
        self, 
        db: Session, 
        conversation_id: str, 
        user_message: str
    ) -> Dict[str, Any]:
        """Process message with Claude-level memory."""
        
        lock = self._get_conversation_lock(conversation_id)
        
        async with lock:
            try:
                # 1) Store user message
                user_msg_id = str(uuid.uuid4())
                await asyncio.to_thread(
                    memory_manager.store_message,
                    db, user_msg_id, conversation_id, "user", user_message
                )

                # 2) Build SMART context (Claude-level) ← CHANGED
                smart_context = await asyncio.to_thread(
                    memory_manager.build_smart_context,
                    db, conversation_id, user_message
                )

                # 3) Build intelligent prompt ← CHANGED
                final_prompt = memory_manager.build_final_prompt(smart_context, user_message)

                # 4) Call agent
                assistant_message = await self._call_agent(conversation_id, final_prompt)

                # 5) Store assistant message
                assistant_msg_id = str(uuid.uuid4())
                await asyncio.to_thread(
                    memory_manager.store_message,
                    db, assistant_msg_id, conversation_id, "assistant", assistant_message
                )

                # 6) Update conversation metadata
                await self._update_conversation_metadata(db, conversation_id)

                # 7) Progressive summarization (non-blocking) ← CHANGED
                asyncio.create_task(
                    memory_manager.create_progressive_summary(
                        db, conversation_id, self.summarizer_agent
                    )
                )

                # 8) Return response with stats ← ENHANCED
                return {
                    "conversation_id": conversation_id,
                    "user_message": user_message,
                    "assistant_message": assistant_message,
                    "context_tokens": smart_context.get("total_tokens", 0),
                    "relevant_count": len(smart_context.get("relevant_memory", [])),
                    "recent_count": len(smart_context.get("working_memory", [])),
                    "summary_count": len(smart_context.get("summary_layers", [])),
                    "entities": smart_context.get("entity_memory", {}),
                    "stats": smart_context.get("stats", {})
                }

            except Exception as e:
                db.rollback()
                print(f"Error processing message: {e}")
                raise RuntimeError(f"Failed to process message: {str(e)}")
            
    def _build_prompt(self, context: Dict, user_message: str) -> str:
        """Build the prompt from context and user message."""
        parts = []
        
        if context.get("summary"):
            parts.append(f"Summary:\n{context['summary']}\n")

        if context.get("relevant_messages"):
            parts.append("Relevant messages:\n")
            for m in context["relevant_messages"]:
                parts.append(f"- {m['role']}: {m['content']}")

        if context.get("recent_messages"):
            parts.append("\nRecent messages:")
            for m in context["recent_messages"]:
                parts.append(f"\n{m['role']}: {m['content']}")

        parts.append(f"\nUser: {user_message}\nAssistant:")
        return "\n".join(parts)

    async def _call_agent(self, conversation_id: str, prompt: str) -> str:
        """Call the agent with fallback for different API signatures."""
        try:
            result = await self.agent.run(prompt, thread_id=conversation_id)
        except TypeError:
            # Fallback for different API signature
            result = await self.agent.run(
                prompt, 
                invocation_context={"thread_id": conversation_id}
            )
        
        # Debug: Log the result structure
        logger.info(f"Agent result type: {type(result)}")
        logger.info(f"Agent result attributes: {[x for x in dir(result) if not x.startswith('_')]}")
        
        # Extract text from result - handle different response structures
        if hasattr(result, 'text'):
            logger.info("Extracting from result.text")
            return result.text
        elif hasattr(result, 'content'):
            logger.info(f"Extracting from result.content (type: {type(result.content)})")
            # If content is a list of message blocks
            if isinstance(result.content, list):
                text_parts = []
                for i, item in enumerate(result.content):
                    logger.info(f"Content item {i}: {type(item)}")
                    if hasattr(item, 'text'):
                        text_parts.append(item.text)
                    elif isinstance(item, dict) and 'text' in item:
                        text_parts.append(item['text'])
                    elif isinstance(item, str):
                        text_parts.append(item)
                result_text = '\n'.join(text_parts)
                logger.info(f"Extracted text length: {len(result_text)}")
                return result_text
            else:
                return str(result.content)
        elif isinstance(result, dict):
            logger.info("Result is dict, trying common keys")
            return result.get('text', '') or result.get('content', '') or str(result)
        else:
            logger.warning(f"Unknown result structure, converting to string")
            return str(result)

    async def _update_conversation_metadata(self, db: Session, conversation_id: str):
        """Update conversation metadata safely."""
        try:
            conv = db.query(Conversation).filter(
                Conversation.conversation_id == conversation_id
            ).first()
            
            if conv:
                conv.updated_at = datetime.utcnow()
                db.commit()
        except SQLAlchemyError as e:
            db.rollback()
            print(f"Error updating conversation metadata: {e}")

    async def _maybe_create_summary(self, db: Session, conversation_id: str):
        """Create summary if threshold is reached."""
        try:
            total_msgs = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).count()

            if total_msgs > 0 and total_msgs % memory_manager.summary_interval == 0:
                start = max(0, total_msgs - memory_manager.summary_interval)
                await memory_manager.create_summary_async(
                    db, conversation_id, self.summarizer_agent, start, total_msgs
                )
        except Exception as e:
            print(f"Error creating summary: {e}")

    def cleanup(self):
        """Cleanup resources."""
        # Clean up any open store sessions
        if hasattr(self.agent, 'chat_message_store_factory'):
            factory = self.agent.chat_message_store_factory
            if hasattr(factory, '_stores'):
                for store in factory._stores:
                    try:
                        store.close()
                    except:
                        pass


# Factory for FastAPI
def get_agent_service(db_factory):
    return AgentService(db_factory)

