# import os
# import asyncio
# from typing import List, Dict, Tuple, Optional
# from datetime import datetime, timedelta

# from sqlalchemy.orm import Session
# from sqlalchemy.exc import SQLAlchemyError
# from sqlalchemy import desc, and_
# import tiktoken

# from database import Message, MessageEmbedding, ConversationSummary
# from embedding_service import embedding_service


# class MemoryManager:
#     """
#     Enhanced memory manager with:
#     - Async operations
#     - Comprehensive error handling
#     - Caching for embeddings
#     - Batch processing
#     - Performance optimizations
#     """

#     def __init__(self):
#         # Configuration from environment
#         self.recent_count = int(os.getenv("RECENT_MESSAGES_COUNT", "30"))
#         self.relevant_count = int(os.getenv("RELEVANT_MESSAGES_COUNT", "5"))
#         self.summary_interval = int(os.getenv("SUMMARY_INTERVAL", "100"))
#         self.max_context_tokens = int(os.getenv("MAX_CONTEXT_TOKENS", "8000"))
#         self.similarity_threshold = float(os.getenv("SIMILARITY_THRESHOLD", "0.7"))
        
#         # Token encoding
#         try:
#             self.encoding = tiktoken.encoding_for_model("gpt-4")
#         except Exception as e:
#             print(f"Warning: Failed to load tiktoken encoding: {e}")
#             self.encoding = None
        
#         # Simple in-memory cache for recent embeddings
#         self._embedding_cache = {}
#         self._cache_max_size = 100
        
#     def count_tokens(self, text: str) -> int:
#         """
#         Count tokens with fallback to word-based estimation.
#         """
#         if not text:
#             return 0
            
#         try:
#             if self.encoding:
#                 return len(self.encoding.encode(text))
#             else:
#                 # Fallback: rough estimation
#                 return int(len(text.split()) * 1.3)
#         except Exception as e:
#             print(f"Warning: Token counting failed: {e}")
#             return int(len(text.split()) * 1.3)

#     async def store_message_async(
#         self,
#         db: Session,
#         message_id: str,
#         conversation_id: str,
#         role: str,
#         content: str
#     ) -> Optional[Message]:
#         """
#         Async version of store_message with error handling.
#         """
#         try:
#             # Create message
#             token_count = self.count_tokens(content)
#             message = Message(
#                 message_id=message_id,
#                 conversation_id=conversation_id,
#                 role=role,
#                 content=content,
#                 token_count=token_count
#             )
#             db.add(message)
#             db.flush()  # Flush to get the message persisted

#             # Generate and store embedding asynchronously
#             embedding = await asyncio.to_thread(
#                 embedding_service.create_embedding,
#                 content
#             )
            
#             embedding_str = embedding_service.serialize_embedding(embedding)

#             msg_embedding = MessageEmbedding(
#                 message_id=message_id,
#                 embedding=embedding_str
#             )
#             db.add(msg_embedding)
#             db.commit()

#             # Cache the embedding
#             self._cache_embedding(message_id, embedding)

#             return message

#         except SQLAlchemyError as e:
#             db.rollback()
#             print(f"Database error storing message: {e}")
#             return None
#         except Exception as e:
#             db.rollback()
#             print(f"Error storing message: {e}")
#             return None

#     def store_message(
#         self,
#         db: Session,
#         message_id: str,
#         conversation_id: str,
#         role: str,
#         content: str
#     ) -> Optional[Message]:
#         """
#         Synchronous version of store_message (for backward compatibility).
#         """
#         try:
#             token_count = self.count_tokens(content)
#             message = Message(
#                 message_id=message_id,
#                 conversation_id=conversation_id,
#                 role=role,
#                 content=content,
#                 token_count=token_count
#             )
#             db.add(message)
#             db.flush()

#             # Generate and store embedding
#             embedding = embedding_service.create_embedding(content)
#             embedding_str = embedding_service.serialize_embedding(embedding)

#             msg_embedding = MessageEmbedding(
#                 message_id=message_id,
#                 embedding=embedding_str
#             )
#             db.add(msg_embedding)
#             db.commit()

#             # Cache the embedding
#             self._cache_embedding(message_id, embedding)

#             return message

#         except SQLAlchemyError as e:
#             db.rollback()
#             print(f"Database error storing message: {e}")
#             return None
#         except Exception as e:
#             db.rollback()
#             print(f"Error storing message: {e}")
#             return None

#     def _cache_embedding(self, message_id: str, embedding):
#         """Cache an embedding with LRU-style eviction."""
#         if len(self._embedding_cache) >= self._cache_max_size:
#             # Remove oldest entry
#             oldest_key = next(iter(self._embedding_cache))
#             del self._embedding_cache[oldest_key]
        
#         self._embedding_cache[message_id] = embedding

#     def _get_cached_embedding(self, message_id: str):
#         """Retrieve cached embedding if available."""
#         return self._embedding_cache.get(message_id)

#     def get_recent_messages(
#         self,
#         db: Session,
#         conversation_id: str,
#         count: Optional[int] = None
#     ) -> List[Message]:
#         """
#         Get recent messages with error handling.
#         """
#         if count is None:
#             count = self.recent_count

#         try:
#             messages = (
#                 db.query(Message)
#                 .filter(Message.conversation_id == conversation_id)
#                 .order_by(desc(Message.timestamp))
#                 .limit(count)
#                 .all()
#             )
#             return list(reversed(messages))
        
#         except SQLAlchemyError as e:
#             print(f"Error fetching recent messages: {e}")
#             return []

#     def search_relevant_messages(
#         self,
#         db: Session,
#         conversation_id: str,
#         query: str,
#         top_k: Optional[int] = None,
#         similarity_threshold: Optional[float] = None
#     ) -> List[Tuple[Message, float]]:
#         """
#         Search for relevant messages using semantic similarity.
#         Enhanced with caching and batch processing.
#         """
#         if top_k is None:
#             top_k = self.relevant_count
        
#         if similarity_threshold is None:
#             similarity_threshold = self.similarity_threshold

#         try:
#             # Generate query embedding
#             query_embedding = embedding_service.create_embedding(query)

#             # Fetch messages with embeddings (optimized query)
#             messages_with_embeddings = (
#                 db.query(Message, MessageEmbedding)
#                 .join(MessageEmbedding, Message.message_id == MessageEmbedding.message_id)
#                 .filter(Message.conversation_id == conversation_id)
#                 .all()
#             )

#             if not messages_with_embeddings:
#                 return []

#             # Calculate similarities
#             results = []
#             for msg, msg_embedding in messages_with_embeddings:
#                 try:
#                     stored_embedding = embedding_service.deserialize_embedding(
#                         msg_embedding.embedding
#                     )
#                     similarity = embedding_service.cosine_similarity(
#                         query_embedding,
#                         stored_embedding
#                     )
                    
#                     # Only include if above threshold
#                     if similarity >= similarity_threshold:
#                         results.append((msg, float(similarity)))
                
#                 except Exception as e:
#                     print(f"Error calculating similarity for message {msg.message_id}: {e}")
#                     continue

#             # Sort by similarity (descending)
#             results.sort(key=lambda x: x[1], reverse=True)
            
#             return results[:top_k]

#         except SQLAlchemyError as e:
#             print(f"Database error searching messages: {e}")
#             return []
#         except Exception as e:
#             print(f"Error searching relevant messages: {e}")
#             return []

#     def get_conversation_summary(
#         self,
#         db: Session,
#         conversation_id: str
#     ) -> str:
#         """
#         Get the most recent conversation summary.
#         """
#         try:
#             summary = (
#                 db.query(ConversationSummary)
#                 .filter(ConversationSummary.conversation_id == conversation_id)
#                 .order_by(desc(ConversationSummary.created_at))
#                 .first()
#             )
#             return summary.summary_text if summary else ""
        
#         except SQLAlchemyError as e:
#             print(f"Error fetching conversation summary: {e}")
#             return ""

#     def build_context(
#         self,
#         db: Session,
#         conversation_id: str,
#         new_message: str,
#         max_tokens: Optional[int] = None
#     ) -> Dict:
#         """
#         Build comprehensive context for the agent with intelligent token management.
#         """
#         if max_tokens is None:
#             max_tokens = self.max_context_tokens

#         context = {
#             "summary": "",
#             "relevant_messages": [],
#             "recent_messages": [],
#             "tokens_used": 0
#         }

#         try:
#             # 1. Get message count for summary decision
#             message_count = (
#                 db.query(Message)
#                 .filter(Message.conversation_id == conversation_id)
#                 .count()
#             )

#             # 2. Get summary if conversation is long enough
#             if message_count > self.summary_interval:
#                 summary = self.get_conversation_summary(db, conversation_id)
#                 if summary:
#                     context["summary"] = summary
#                     context["tokens_used"] += self.count_tokens(summary)

#             # 3. Get recent messages (most recent context)
#             recent_messages = self.get_recent_messages(db, conversation_id)
#             recent_ids = {m.message_id for m in recent_messages[-10:]}

#             # 4. Search for relevant messages (semantic search)
#             relevant_results = self.search_relevant_messages(
#                 db, conversation_id, new_message
#             )

#             # Filter out messages that are already in recent
#             relevant_messages = [
#                 (msg, score) for msg, score in relevant_results
#                 if msg.message_id not in recent_ids
#             ]

#             # 5. Budget tokens intelligently
#             # Reserve: 30% for relevant, 60% for recent, 10% buffer
#             relevant_budget = int(max_tokens * 0.30)
#             recent_budget = int(max_tokens * 0.60)
#             tokens_used = context["tokens_used"]

#             # Add relevant messages (up to 3 most relevant)
#             for msg, score in relevant_messages[:3]:
#                 msg_tokens = msg.token_count or self.count_tokens(msg.content)
                
#                 if tokens_used + msg_tokens <= tokens_used + relevant_budget:
#                     context["relevant_messages"].append({
#                         "role": msg.role,
#                         "content": msg.content,
#                         "similarity": float(score),
#                         "timestamp": msg.timestamp.isoformat()
#                     })
#                     tokens_used += msg_tokens

#             # Add recent messages (as many as fit)
#             for msg in recent_messages:
#                 msg_tokens = msg.token_count or self.count_tokens(msg.content)
                
#                 if tokens_used + msg_tokens <= context["tokens_used"] + relevant_budget + recent_budget:
#                     context["recent_messages"].append({
#                         "role": msg.role,
#                         "content": msg.content,
#                         "timestamp": msg.timestamp.isoformat()
#                     })
#                     tokens_used += msg_tokens
#                 else:
#                     break

#             context["tokens_used"] = tokens_used
            
#             return context

#         except Exception as e:
#             print(f"Error building context: {e}")
#             # Return safe empty context
#             return {
#                 "summary": "",
#                 "relevant_messages": [],
#                 "recent_messages": [],
#                 "tokens_used": 0
#             }

#     async def create_summary_async(
#         self,
#         db: Session,
#         conversation_id: str,
#         summarizer_agent,
#         start_msg: int,
#         end_msg: int
#     ) -> Optional[str]:
#         """
#         Create a conversation summary asynchronously with error handling.
#         """
#         try:
#             # Fetch messages in range
#             messages = (
#                 db.query(Message)
#                 .filter(Message.conversation_id == conversation_id)
#                 .order_by(Message.timestamp.asc())
#                 .all()
#             )

#             if not messages:
#                 print("No messages found for summarization")
#                 return None

#             # Get message range (with bounds checking)
#             start_idx = max(0, min(start_msg, len(messages)))
#             end_idx = min(end_msg, len(messages))
            
#             if start_idx >= end_idx:
#                 print(f"Invalid message range: {start_idx} to {end_idx}")
#                 return None

#             msg_range = messages[start_idx:end_idx]

#             # Build conversation text
#             conv_text = "\n".join([
#                 f"{msg.role}: {msg.content}" for msg in msg_range
#             ])

#             # Truncate if too long (safety check)
#             max_conv_length = 10000  # characters
#             if len(conv_text) > max_conv_length:
#                 conv_text = conv_text[:max_conv_length] + "\n[... truncated ...]"

#             summary_prompt = f"""Summarize the following conversation concisely (2–3 sentences). 
# Focus on:
# - Main topics discussed
# - Key decisions or conclusions
# - Critical context for future reference

# Conversation:
# {conv_text}

# Summary:"""

#             # Run summary agent
#             result = await summarizer_agent.run(summary_prompt)
#             summary_text = result.text if hasattr(result, 'text') else str(result)

#             # Store summary
#             record = ConversationSummary(
#                 conversation_id=conversation_id,
#                 message_range_start=start_idx,
#                 message_range_end=end_idx,
#                 summary_text=summary_text
#             )
#             db.add(record)
#             db.commit()

#             return summary_text

#         except SQLAlchemyError as e:
#             db.rollback()
#             print(f"Database error creating summary: {e}")
#             return None
#         except Exception as e:
#             print(f"Error creating summary: {e}")
#             return None

#     def batch_store_messages(
#         self,
#         db: Session,
#         messages: List[Dict]
#     ) -> List[Message]:
#         """
#         Store multiple messages in a batch for efficiency.
        
#         Args:
#             messages: List of dicts with keys: message_id, conversation_id, role, content
#         """
#         stored_messages = []
        
#         try:
#             # Create all message objects
#             for msg_data in messages:
#                 token_count = self.count_tokens(msg_data["content"])
#                 message = Message(
#                     message_id=msg_data["message_id"],
#                     conversation_id=msg_data["conversation_id"],
#                     role=msg_data["role"],
#                     content=msg_data["content"],
#                     token_count=token_count
#                 )
#                 db.add(message)
#                 stored_messages.append(message)
            
#             db.flush()

#             # Generate embeddings in batch
#             contents = [msg["content"] for msg in messages]
#             embeddings = [embedding_service.create_embedding(c) for c in contents]

#             # Store embeddings
#             for i, msg_data in enumerate(messages):
#                 embedding_str = embedding_service.serialize_embedding(embeddings[i])
#                 msg_embedding = MessageEmbedding(
#                     message_id=msg_data["message_id"],
#                     embedding=embedding_str
#                 )
#                 db.add(msg_embedding)
#                 self._cache_embedding(msg_data["message_id"], embeddings[i])

#             db.commit()
#             return stored_messages

#         except Exception as e:
#             db.rollback()
#             print(f"Error in batch store: {e}")
#             return []

#     def clear_old_cache(self):
#         """Clear the embedding cache (for memory management)."""
#         self._embedding_cache.clear()

#     def get_stats(self, db: Session, conversation_id: str) -> Dict:
#         """Get statistics about a conversation."""
#         try:
#             message_count = (
#                 db.query(Message)
#                 .filter(Message.conversation_id == conversation_id)
#                 .count()
#             )
            
#             total_tokens = (
#                 db.query(Message.token_count)
#                 .filter(Message.conversation_id == conversation_id)
#             )
#             total_tokens = sum(t[0] or 0 for t in total_tokens.all())
            
#             summary_count = (
#                 db.query(ConversationSummary)
#                 .filter(ConversationSummary.conversation_id == conversation_id)
#                 .count()
#             )

#             return {
#                 "message_count": message_count,
#                 "total_tokens": total_tokens,
#                 "summary_count": summary_count,
#                 "cache_size": len(self._embedding_cache)
#             }
#         except Exception as e:
#             print(f"Error getting stats: {e}")
#             return {
#                 "message_count": 0,
#                 "total_tokens": 0,
#                 "summary_count": 0,
#                 "cache_size": 0
#             }


# # Global singleton instance
# memory_manager = MemoryManager()

import os
import asyncio
from typing import List, Dict, Tuple, Optional
from datetime import datetime, timedelta

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import desc, and_
import tiktoken

from database import Message, MessageEmbedding, ConversationSummary
from embedding_service import embedding_service


class MemoryManager:
    """
    Enhanced memory manager with:
    - Async operations
    - Comprehensive error handling
    - Caching for embeddings
    - Batch processing
    - Performance optimizations
    """

    def __init__(self):
        # Configuration from environment
        self.recent_count = int(os.getenv("RECENT_MESSAGES_COUNT", "30"))
        self.relevant_count = int(os.getenv("RELEVANT_MESSAGES_COUNT", "5"))
        self.summary_interval = int(os.getenv("SUMMARY_INTERVAL", "100"))
        self.max_context_tokens = int(os.getenv("MAX_CONTEXT_TOKENS", "8000"))
        self.similarity_threshold = float(os.getenv("SIMILARITY_THRESHOLD", "0.5"))
        
        # Token encoding
        try:
            self.encoding = tiktoken.encoding_for_model("gpt-4")
        except Exception as e:
            print(f"Warning: Failed to load tiktoken encoding: {e}")
            self.encoding = None
        
        # Simple in-memory cache for recent embeddings
        self._embedding_cache = {}
        self._cache_max_size = 100
        
    def count_tokens(self, text: str) -> int:
        """
        Count tokens with fallback to word-based estimation.
        """
        if not text:
            return 0
            
        try:
            if self.encoding:
                return len(self.encoding.encode(text))
            else:
                # Fallback: rough estimation
                return int(len(text.split()) * 1.3)
        except Exception as e:
            print(f"Warning: Token counting failed: {e}")
            return int(len(text.split()) * 1.3)

    async def store_message_async(
        self,
        db: Session,
        message_id: str,
        conversation_id: str,
        role: str,
        content: str,
        generate_embedding: bool = True
    ) -> Optional[Message]:
        """
        Async version of store_message with optional embedding generation.
        Set generate_embedding=False for faster initial storage.
        """
        try:
            # Create message
            token_count = self.count_tokens(content)
            message = Message(
                message_id=message_id,
                conversation_id=conversation_id,
                role=role,
                content=content,
                token_count=token_count
            )
            db.add(message)
            db.flush()  # Flush to get the message persisted

            # Optionally generate embedding (can be done later)
            if generate_embedding:
                # Generate and store embedding asynchronously
                embedding = await asyncio.to_thread(
                    embedding_service.create_embedding,
                    content
                )
                
                embedding_str = embedding_service.serialize_embedding(embedding)

                msg_embedding = MessageEmbedding(
                    message_id=message_id,
                    embedding=embedding_str
                )
                db.add(msg_embedding)
                
                # Cache the embedding
                self._cache_embedding(message_id, embedding)
            
            db.commit()
            return message

        except SQLAlchemyError as e:
            db.rollback()
            print(f"Database error storing message: {e}")
            return None
        except Exception as e:
            db.rollback()
            print(f"Error storing message: {e}")
            return None

    def store_message(
        self,
        db: Session,
        message_id: str,
        conversation_id: str,
        role: str,
        content: str,
        generate_embedding: bool = True
    ) -> Optional[Message]:
        """
        Synchronous version of store_message (for backward compatibility).
        Set generate_embedding=False for faster storage.
        """
        try:
            token_count = self.count_tokens(content)
            message = Message(
                message_id=message_id,
                conversation_id=conversation_id,
                role=role,
                content=content,
                token_count=token_count
            )
            db.add(message)
            db.flush()

            # Optionally generate embedding
            if generate_embedding:
                # Generate and store embedding
                embedding = embedding_service.create_embedding(content)
                embedding_str = embedding_service.serialize_embedding(embedding)

                msg_embedding = MessageEmbedding(
                    message_id=message_id,
                    embedding=embedding_str
                )
                db.add(msg_embedding)
                
                # Cache the embedding
                self._cache_embedding(message_id, embedding)
            
            db.commit()
            return message

        except SQLAlchemyError as e:
            db.rollback()
            print(f"Database error storing message: {e}")
            return None
        except Exception as e:
            db.rollback()
            print(f"Error storing message: {e}")
            return None

    def _cache_embedding(self, message_id: str, embedding):
        """Cache an embedding with LRU-style eviction."""
        if len(self._embedding_cache) >= self._cache_max_size:
            # Remove oldest entry
            oldest_key = next(iter(self._embedding_cache))
            del self._embedding_cache[oldest_key]
        
        self._embedding_cache[message_id] = embedding

    def _get_cached_embedding(self, message_id: str):
        """Retrieve cached embedding if available."""
        return self._embedding_cache.get(message_id)

    def get_recent_messages(
        self,
        db: Session,
        conversation_id: str,
        count: Optional[int] = None
    ) -> List[Message]:
        """
        Get recent messages with error handling.
        """
        if count is None:
            count = self.recent_count

        try:
            messages = (
                db.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .order_by(desc(Message.timestamp))
                .limit(count)
                .all()
            )
            return list(reversed(messages))
        
        except SQLAlchemyError as e:
            print(f"Error fetching recent messages: {e}")
            return []

    def search_relevant_messages(
        self,
        db: Session,
        conversation_id: str,
        query: str,
        top_k: Optional[int] = None,
        similarity_threshold: Optional[float] = None
    ) -> List[Tuple[Message, float]]:
        """
        Search for relevant messages using semantic similarity.
        Enhanced with caching and batch processing.
        """
        if top_k is None:
            top_k = self.relevant_count
        
        if similarity_threshold is None:
            similarity_threshold = self.similarity_threshold

        try:
            # Generate query embedding
            query_embedding = embedding_service.create_embedding(query)

            # Fetch messages with embeddings (optimized query)
            messages_with_embeddings = (
                db.query(Message, MessageEmbedding)
                .join(MessageEmbedding, Message.message_id == MessageEmbedding.message_id)
                .filter(Message.conversation_id == conversation_id)
                .all()
            )

            if not messages_with_embeddings:
                return []

            # Calculate similarities
            results = []
            for msg, msg_embedding in messages_with_embeddings:
                try:
                    stored_embedding = embedding_service.deserialize_embedding(
                        msg_embedding.embedding
                    )
                    similarity = embedding_service.cosine_similarity(
                        query_embedding,
                        stored_embedding
                    )
                    
                    # Only include if above threshold
                    if similarity >= similarity_threshold:
                        results.append((msg, float(similarity)))
                
                except Exception as e:
                    print(f"Error calculating similarity for message {msg.message_id}: {e}")
                    continue

            # Sort by similarity (descending)
            results.sort(key=lambda x: x[1], reverse=True)
            
            return results[:top_k]

        except SQLAlchemyError as e:
            print(f"Database error searching messages: {e}")
            return []
        except Exception as e:
            print(f"Error searching relevant messages: {e}")
            return []

    def get_conversation_summary(
        self,
        db: Session,
        conversation_id: str
    ) -> str:
        """
        Get the most recent conversation summary.
        """
        try:
            summary = (
                db.query(ConversationSummary)
                .filter(ConversationSummary.conversation_id == conversation_id)
                .order_by(desc(ConversationSummary.created_at))
                .first()
            )
            return summary.summary_text if summary else ""
        
        except SQLAlchemyError as e:
            print(f"Error fetching conversation summary: {e}")
            return ""

    def build_context(
        self,
        db: Session,
        conversation_id: str,
        new_message: str,
        max_tokens: Optional[int] = None
    ) -> Dict:
        """
        Build comprehensive context for the agent with intelligent token management.
        """
        if max_tokens is None:
            max_tokens = self.max_context_tokens

        context = {
            "summary": "",
            "relevant_messages": [],
            "recent_messages": [],
            "tokens_used": 0
        }

        try:
            # 1. Get message count for summary decision
            message_count = (
                db.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .count()
            )

            # 2. Get summary if conversation is long enough
            if message_count > self.summary_interval:
                summary = self.get_conversation_summary(db, conversation_id)
                if summary:
                    context["summary"] = summary
                    context["tokens_used"] += self.count_tokens(summary)

            # 3. Get recent messages (most recent context)
            recent_messages = self.get_recent_messages(db, conversation_id)
            recent_ids = {m.message_id for m in recent_messages[-10:]}

            # 4. Search for relevant messages (semantic search)
            relevant_results = self.search_relevant_messages(
                db, conversation_id, new_message
            )

            # Filter out messages that are already in recent
            relevant_messages = [
                (msg, score) for msg, score in relevant_results
                if msg.message_id not in recent_ids
            ]

            # 5. Budget tokens intelligently
            # Reserve: 30% for relevant, 60% for recent, 10% buffer
            relevant_budget = int(max_tokens * 0.30)
            recent_budget = int(max_tokens * 0.60)
            tokens_used = context["tokens_used"]

            # Add relevant messages (up to 3 most relevant)
            for msg, score in relevant_messages[:3]:
                msg_tokens = msg.token_count or self.count_tokens(msg.content)
                
                if tokens_used + msg_tokens <= tokens_used + relevant_budget:
                    context["relevant_messages"].append({
                        "role": msg.role,
                        "content": msg.content,
                        "similarity": float(score),
                        "timestamp": msg.timestamp.isoformat()
                    })
                    tokens_used += msg_tokens

            # Add recent messages (as many as fit)
            for msg in recent_messages:
                msg_tokens = msg.token_count or self.count_tokens(msg.content)
                
                if tokens_used + msg_tokens <= context["tokens_used"] + relevant_budget + recent_budget:
                    context["recent_messages"].append({
                        "role": msg.role,
                        "content": msg.content,
                        "timestamp": msg.timestamp.isoformat()
                    })
                    tokens_used += msg_tokens
                else:
                    break

            context["tokens_used"] = tokens_used
            
            return context

        except Exception as e:
            print(f"Error building context: {e}")
            # Return safe empty context
            return {
                "summary": "",
                "relevant_messages": [],
                "recent_messages": [],
                "tokens_used": 0
            }

    async def create_summary_async(
        self,
        db: Session,
        conversation_id: str,
        summarizer_agent,
        start_msg: int,
        end_msg: int
    ) -> Optional[str]:
        """
        Create a conversation summary asynchronously with error handling.
        """
        try:
            # Fetch messages in range
            messages = (
                db.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .order_by(Message.timestamp.asc())
                .all()
            )

            if not messages:
                print("No messages found for summarization")
                return None

            # Get message range (with bounds checking)
            start_idx = max(0, min(start_msg, len(messages)))
            end_idx = min(end_msg, len(messages))
            
            if start_idx >= end_idx:
                print(f"Invalid message range: {start_idx} to {end_idx}")
                return None

            msg_range = messages[start_idx:end_idx]

            # Build conversation text
            conv_text = "\n".join([
                f"{msg.role}: {msg.content}" for msg in msg_range
            ])

            # Truncate if too long (safety check)
            max_conv_length = 10000  # characters
            if len(conv_text) > max_conv_length:
                conv_text = conv_text[:max_conv_length] + "\n[... truncated ...]"

            summary_prompt = f"""Summarize the following conversation concisely (2–3 sentences). 
Focus on:
- Main topics discussed
- Key decisions or conclusions
- Critical context for future reference

Conversation:
{conv_text}

Summary:"""

            # Run summary agent
            result = await summarizer_agent.run(summary_prompt)
            summary_text = result.text if hasattr(result, 'text') else str(result)

            # Store summary
            record = ConversationSummary(
                conversation_id=conversation_id,
                message_range_start=start_idx,
                message_range_end=end_idx,
                summary_text=summary_text
            )
            db.add(record)
            db.commit()

            return summary_text

        except SQLAlchemyError as e:
            db.rollback()
            print(f"Database error creating summary: {e}")
            return None
        except Exception as e:
            print(f"Error creating summary: {e}")
            return None

    def batch_store_messages(
        self,
        db: Session,
        messages: List[Dict]
    ) -> List[Message]:
        """
        Store multiple messages in a batch for efficiency.
        
        Args:
            messages: List of dicts with keys: message_id, conversation_id, role, content
        """
        stored_messages = []
        
        try:
            # Create all message objects
            for msg_data in messages:
                token_count = self.count_tokens(msg_data["content"])
                message = Message(
                    message_id=msg_data["message_id"],
                    conversation_id=msg_data["conversation_id"],
                    role=msg_data["role"],
                    content=msg_data["content"],
                    token_count=token_count
                )
                db.add(message)
                stored_messages.append(message)
            
            db.flush()

            # Generate embeddings in batch
            contents = [msg["content"] for msg in messages]
            embeddings = [embedding_service.create_embedding(c) for c in contents]

            # Store embeddings
            for i, msg_data in enumerate(messages):
                embedding_str = embedding_service.serialize_embedding(embeddings[i])
                msg_embedding = MessageEmbedding(
                    message_id=msg_data["message_id"],
                    embedding=embedding_str
                )
                db.add(msg_embedding)
                self._cache_embedding(msg_data["message_id"], embeddings[i])

            db.commit()
            return stored_messages

        except Exception as e:
            db.rollback()
            print(f"Error in batch store: {e}")
            return []

    def clear_old_cache(self):
        """Clear the embedding cache (for memory management)."""
        self._embedding_cache.clear()

    async def generate_embedding_for_message_async(
        self,
        db: Session,
        message_id: str,
        content: str
    ) -> bool:
        """
        Generate and store embedding for an existing message.
        Use this to generate embeddings in the background.
        """
        try:
            # Check if embedding already exists
            existing = db.query(MessageEmbedding).filter(
                MessageEmbedding.message_id == message_id
            ).first()
            
            if existing:
                return True  # Already has embedding
            
            # Generate embedding
            embedding = await asyncio.to_thread(
                embedding_service.create_embedding,
                content
            )
            
            embedding_str = embedding_service.serialize_embedding(embedding)
            
            # Store embedding
            msg_embedding = MessageEmbedding(
                message_id=message_id,
                embedding=embedding_str
            )
            db.add(msg_embedding)
            db.commit()
            
            # Cache it
            self._cache_embedding(message_id, embedding)
            
            return True
            
        except Exception as e:
            db.rollback()
            print(f"Error generating embedding: {e}")
            return False

    def get_stats(self, db: Session, conversation_id: str) -> Dict:
        """Get statistics about a conversation."""
        try:
            message_count = (
                db.query(Message)
                .filter(Message.conversation_id == conversation_id)
                .count()
            )
            
            total_tokens = (
                db.query(Message.token_count)
                .filter(Message.conversation_id == conversation_id)
            )
            total_tokens = sum(t[0] or 0 for t in total_tokens.all())
            
            summary_count = (
                db.query(ConversationSummary)
                .filter(ConversationSummary.conversation_id == conversation_id)
                .count()
            )

            return {
                "message_count": message_count,
                "total_tokens": total_tokens,
                "summary_count": summary_count,
                "cache_size": len(self._embedding_cache)
            }
        except Exception as e:
            print(f"Error getting stats: {e}")
            return {
                "message_count": 0,
                "total_tokens": 0,
                "summary_count": 0,
                "cache_size": 0
            }


# Global singleton instance
memory_manager = MemoryManager()