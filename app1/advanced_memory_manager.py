import os
import re
import asyncio
from typing import List, Dict, Tuple, Optional
from datetime import datetime, timedelta

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import desc, and_
import tiktoken

from database import Message, MessageEmbedding, ConversationSummary
from embedding_service import embedding_service


class AdvancedMemoryManager:
    """
    Claude-level memory management with:
    - Hierarchical summarization (micro/mini/macro)
    - Smart token budgeting
    - Entity extraction and memory
    - Message importance scoring
    - Progressive summarization
    - Intelligent context building
    """

    def __init__(self):
        # ============================================================
        # CONFIGURATION
        # ============================================================
        
        # Memory tier sizes
        self.working_memory_size = int(os.getenv("WORKING_MEMORY_SIZE", "10"))
        self.semantic_search_size = int(os.getenv("SEMANTIC_SEARCH_SIZE", "5"))
        self.recent_count = int(os.getenv("RECENT_MESSAGES_COUNT", "50"))
        
        # Token budgeting
        self.max_context_tokens = int(os.getenv("MAX_CONTEXT_TOKENS", "8000"))
        self.token_budgets = {
            "working": 0.50,   # 50% for recent messages
            "relevant": 0.25,  # 25% for semantic search
            "summary": 0.20,   # 20% for summaries
            "buffer": 0.05     # 5% safety buffer
        }
        
        # Similarity and importance thresholds
        self.similarity_threshold = float(os.getenv("SIMILARITY_THRESHOLD", "0.65"))
        self.importance_threshold = float(os.getenv("IMPORTANCE_THRESHOLD", "0.6"))
        
        # Hierarchical summarization intervals
        self.summary_levels = {
            "micro": int(os.getenv("MICRO_SUMMARY_INTERVAL", "50")),
            "mini": int(os.getenv("MINI_SUMMARY_INTERVAL", "200")),
            "macro": int(os.getenv("MACRO_SUMMARY_INTERVAL", "1000"))
        }
        
        # Token encoding
        try:
            self.encoding = tiktoken.encoding_for_model("gpt-4")
        except Exception as e:
            print(f"Warning: Failed to load tiktoken encoding: {e}")
            self.encoding = None
        
        # In-memory caches
        self._embedding_cache = {}
        self._cache_max_size = 100
        self._entity_cache = {}  # Cache for extracted entities
        
        print(f"[AdvancedMemoryManager] Initialized with:")
        print(f"  - Working memory: {self.working_memory_size} messages")
        print(f"  - Semantic search: {self.semantic_search_size} messages")
        print(f"  - Max context tokens: {self.max_context_tokens}")
        print(f"  - Summary levels: {self.summary_levels}")

    # ============================================================
    # TOKEN COUNTING
    # ============================================================
    
    def count_tokens(self, text: str) -> int:
        """Count tokens with fallback to word-based estimation."""
        if not text:
            return 0
            
        try:
            if self.encoding:
                return len(self.encoding.encode(text))
            else:
                return int(len(text.split()) * 1.3)
        except Exception as e:
            return int(len(text.split()) * 1.3)

    # ============================================================
    # MESSAGE IMPORTANCE SCORING
    # ============================================================
    
    def calculate_message_importance(self, message: str, role: str = "user") -> float:
        """
        Calculate importance score for a message (0.0 to 1.0)
        Higher score = more important
        """
        score = 0.5  # Base score
        msg_lower = message.lower()
        
        # Important keywords increase score
        important_keywords = [
            'important', 'critical', 'urgent', 'remember', 'note',
            'decision', 'agreed', 'conclusion', 'action item', 'todo',
            'deadline', 'must', 'should', 'need to', 'don\'t forget'
        ]
        
        keyword_count = sum(1 for kw in important_keywords if kw in msg_lower)
        score += min(keyword_count * 0.1, 0.3)
        
        # Questions are generally important (seeking information)
        if '?' in message:
            score += 0.1
        
        # Long, detailed messages are often important
        word_count = len(message.split())
        if word_count > 50:
            score += 0.1
        elif word_count < 10:
            score -= 0.2  # Very short messages less important
        
        # Assistant messages with code or structured content
        if role == "assistant":
            if '```' in message or any(kw in msg_lower for kw in ['here is', 'here\'s', 'let me']):
                score += 0.15
        
        return max(0.0, min(1.0, score))

    # ============================================================
    # ENTITY EXTRACTION
    # ============================================================
    
    def extract_entities(self, messages: List[Message]) -> Dict:
        """
        Extract important entities from messages:
        - People names
        - Dates
        - Facts and preferences
        - Technical terms
        """
        entities = {
            "people": set(),
            "dates": set(),
            "facts": [],
            "preferences": [],
            "technical_terms": set()
        }
        
        for msg in messages:
            content = msg.content
            
            # Extract names (capitalized words, excluding common words)
            common_words = {'The', 'This', 'That', 'These', 'Those', 'What', 'When', 'Where', 'Why', 'How'}
            names = re.findall(r'\b[A-Z][a-z]+\b', content)
            entities["people"].update([n for n in names if n not in common_words])
            
            # Extract dates
            date_patterns = [
                r'\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b',
                r'\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b',
                r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b'
            ]
            for pattern in date_patterns:
                dates = re.findall(pattern, content, re.IGNORECASE)
                entities["dates"].update(dates)
            
            # Extract user preferences
            preference_indicators = ['i like', 'i prefer', 'i enjoy', 'i love', 'i hate', 'i dislike']
            for indicator in preference_indicators:
                if indicator in content.lower():
                    # Extract the sentence containing the preference
                    sentences = content.split('.')
                    for sentence in sentences:
                        if indicator in sentence.lower():
                            entities["preferences"].append(sentence.strip())
            
            # Extract important facts (sentences with "remember" or "important")
            fact_indicators = ['remember', 'important', 'note that', 'keep in mind', 'fyi']
            for indicator in fact_indicators:
                if indicator in content.lower():
                    sentences = content.split('.')
                    for sentence in sentences:
                        if indicator in sentence.lower():
                            entities["facts"].append(sentence.strip())
            
            # Extract technical terms (code, commands, file paths)
            code_blocks = re.findall(r'`([^`]+)`', content)
            entities["technical_terms"].update(code_blocks)
        
        # Convert sets to sorted lists, limit size
        return {
            "people": sorted(list(entities["people"]))[:15],
            "dates": sorted(list(entities["dates"]))[:15],
            "facts": entities["facts"][:10],
            "preferences": entities["preferences"][:10],
            "technical_terms": sorted(list(entities["technical_terms"]))[:20]
        }

    # ============================================================
    # MESSAGE STORAGE
    # ============================================================
    
    async def store_message_async(
        self,
        db: Session,
        message_id: str,
        conversation_id: str,
        role: str,
        content: str,
        generate_embedding: bool = True
    ) -> Optional[Message]:
        """Store message with importance scoring and async embedding."""
        try:
            token_count = self.count_tokens(content)
            importance = self.calculate_message_importance(content, role)
            
            message = Message(
                message_id=message_id,
                conversation_id=conversation_id,
                role=role,
                content=content,
                token_count=token_count
            )
            db.add(message)
            db.flush()

            if generate_embedding:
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
        """Synchronous message storage."""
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

            if generate_embedding:
                embedding = embedding_service.create_embedding(content)
                embedding_str = embedding_service.serialize_embedding(embedding)

                msg_embedding = MessageEmbedding(
                    message_id=message_id,
                    embedding=embedding_str
                )
                db.add(msg_embedding)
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

    # ============================================================
    # CACHE MANAGEMENT
    # ============================================================
    
    def _cache_embedding(self, message_id: str, embedding):
        """Cache an embedding with LRU eviction."""
        if len(self._embedding_cache) >= self._cache_max_size:
            oldest_key = next(iter(self._embedding_cache))
            del self._embedding_cache[oldest_key]
        self._embedding_cache[message_id] = embedding

    def _get_cached_embedding(self, message_id: str):
        """Retrieve cached embedding."""
        return self._embedding_cache.get(message_id)

    def clear_old_cache(self):
        """Clear caches for memory management."""
        self._embedding_cache.clear()
        self._entity_cache.clear()

    # ============================================================
    # MESSAGE RETRIEVAL
    # ============================================================
    
    def get_recent_messages(
        self,
        db: Session,
        conversation_id: str,
        count: Optional[int] = None
    ) -> List[Message]:
        """Get most recent messages."""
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
        """Semantic search for relevant messages."""
        if top_k is None:
            top_k = self.semantic_search_size
        
        if similarity_threshold is None:
            similarity_threshold = self.similarity_threshold

        try:
            query_embedding = embedding_service.create_embedding(query)

            messages_with_embeddings = (
                db.query(Message, MessageEmbedding)
                .join(MessageEmbedding, Message.message_id == MessageEmbedding.message_id)
                .filter(Message.conversation_id == conversation_id)
                .all()
            )

            if not messages_with_embeddings:
                return []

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
                    
                    if similarity >= similarity_threshold:
                        results.append((msg, float(similarity)))
                except Exception as e:
                    continue

            results.sort(key=lambda x: x[1], reverse=True)
            return results[:top_k]

        except Exception as e:
            print(f"Error searching relevant messages: {e}")
            return []

    # ============================================================
    # HIERARCHICAL SUMMARIZATION
    # ============================================================
    
    def get_hierarchical_summaries(
        self,
        db: Session,
        conversation_id: str
    ) -> List[ConversationSummary]:
        """Get all summaries ordered by importance."""
        try:
            summaries = (
                db.query(ConversationSummary)
                .filter(ConversationSummary.conversation_id == conversation_id)
                .order_by(desc(ConversationSummary.created_at))
                .limit(10)  # Get last 10 summaries
                .all()
            )
            return summaries
        except SQLAlchemyError as e:
            print(f"Error fetching summaries: {e}")
            return []

    async def create_progressive_summary(
        self,
        db: Session,
        conversation_id: str,
        agent
    ) -> None:
        """
        Create summaries at multiple levels (micro, mini, macro)
        based on conversation length.
        """
        try:
            total_messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).count()
            
            # Check which summary level is needed
            for level, interval in self.summary_levels.items():
                if total_messages % interval == 0 and total_messages > 0:
                    print(f"[AdvancedMemoryManager] Creating {level} summary at {total_messages} messages")
                    
                    start = max(0, total_messages - interval)
                    end = total_messages
                    
                    summary_text = await self._create_level_summary(
                        db, conversation_id, agent, level, start, end
                    )
                    
                    if summary_text:
                        importance = self._calculate_summary_importance(summary_text, level)
                        
                        # Note: Add 'level' and 'importance_score' to your ConversationSummary model
                        # For now, we'll store in summary_text with a prefix
                        prefixed_summary = f"[{level.upper()}] {summary_text}"
                        
                        record = ConversationSummary(
                            conversation_id=conversation_id,
                            message_range_start=start,
                            message_range_end=end,
                            summary_text=prefixed_summary
                        )
                        db.add(record)
                        db.commit()
                        
                        print(f"[AdvancedMemoryManager] {level} summary created (importance: {importance:.2f})")

        except Exception as e:
            print(f"Error in progressive summarization: {e}")

    async def _create_level_summary(
        self,
        db: Session,
        conversation_id: str,
        agent,
        level: str,
        start: int,
        end: int
    ) -> Optional[str]:
        """Create summary based on hierarchical level."""
        try:
            messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).order_by(Message.timestamp.asc()).all()[start:end]
            
            if not messages:
                return None
            
            conv_text = "\n".join([f"{msg.role}: {msg.content}" for msg in messages])
            
            # Truncate if too long
            max_length = 15000 if level == "macro" else 10000
            if len(conv_text) > max_length:
                conv_text = conv_text[:max_length] + "\n[... truncated ...]"
            
            # Level-specific prompts
            if level == "micro":
                prompt = f"""Summarize the last {end - start} messages in 3-4 detailed sentences.
Focus on: specific topics discussed, key points made, and any unresolved questions.

Conversation:
{conv_text}

Micro Summary (3-4 sentences):"""
            
            elif level == "mini":
                prompt = f"""Summarize this conversation section in 2 comprehensive paragraphs.
Focus on: main topics, important details, decisions made, and outcomes.

Conversation:
{conv_text}

Mini Summary (2 paragraphs):"""
            
            else:  # macro
                prompt = f"""Create a high-level overview in 1 detailed paragraph.
Focus on: overall theme, major accomplishments, key insights, and takeaways.

Conversation:
{conv_text}

Macro Summary (1 paragraph):"""
            
            result = await agent.run(prompt)
            summary_text = result.text if hasattr(result, 'text') else str(result)
            
            return summary_text.strip()
            
        except Exception as e:
            print(f"Error creating {level} summary: {e}")
            return None

    def _calculate_summary_importance(self, summary_text: str, level: str) -> float:
        """Calculate importance score for a summary."""
        important_keywords = [
            'important', 'critical', 'urgent', 'decision', 'conclusion',
            'agreed', 'resolved', 'action item', 'todo', 'deadline',
            'key', 'significant', 'major', 'breakthrough'
        ]
        
        text_lower = summary_text.lower()
        keyword_count = sum(1 for kw in important_keywords if kw in text_lower)
        
        # Base scores by level
        base_scores = {"micro": 0.3, "mini": 0.5, "macro": 0.7}
        base = base_scores.get(level, 0.5)
        
        # Adjust by keyword density
        adjustment = min(keyword_count * 0.08, 0.3)
        
        return min(base + adjustment, 1.0)

    # ============================================================
    # SMART CONTEXT BUILDING (Claude-Level)
    # ============================================================
    
    def build_smart_context(
        self,
        db: Session,
        conversation_id: str,
        user_message: str,
        max_tokens: Optional[int] = None
    ) -> Dict:
        """
        Build comprehensive context with intelligent prioritization.
        This is the core of Claude-level memory management.
        """
        if max_tokens is None:
            max_tokens = self.max_context_tokens

        context = {
            "working_memory": [],
            "relevant_memory": [],
            "summary_layers": [],
            "entity_memory": {},
            "total_tokens": 0,
            "stats": {}
        }

        # Calculate token budgets
        budgets = {
            "working": int(max_tokens * self.token_budgets["working"]),
            "relevant": int(max_tokens * self.token_budgets["relevant"]),
            "summary": int(max_tokens * self.token_budgets["summary"])
        }

        tokens_used = 0

        try:
            # ========================================
            # TIER 1: WORKING MEMORY
            # ========================================
            working_msgs = self.get_recent_messages(
                db, conversation_id, self.working_memory_size
            )
            
            for msg in working_msgs:
                msg_tokens = msg.token_count or self.count_tokens(msg.content)
                
                if tokens_used + msg_tokens <= budgets["working"]:
                    context["working_memory"].append({
                        "role": msg.role,
                        "content": msg.content,
                        "timestamp": msg.timestamp.isoformat(),
                        "tokens": msg_tokens
                    })
                    tokens_used += msg_tokens

            # ========================================
            # TIER 2: SEMANTIC MEMORY
            # ========================================
            relevant_results = self.search_relevant_messages(
                db, conversation_id, user_message,
                top_k=self.semantic_search_size
            )
            
            # Filter out working memory messages
            working_ids = {msg.message_id for msg in working_msgs}
            
            for msg, similarity in relevant_results:
                if msg.message_id in working_ids:
                    continue
                    
                msg_tokens = msg.token_count or self.count_tokens(msg.content)
                
                if tokens_used + msg_tokens <= tokens_used + budgets["relevant"]:
                    context["relevant_memory"].append({
                        "role": msg.role,
                        "content": msg.content,
                        "similarity": similarity,
                        "timestamp": msg.timestamp.isoformat(),
                        "tokens": msg_tokens
                    })
                    tokens_used += msg_tokens

            # ========================================
            # TIER 3: HIERARCHICAL SUMMARIES
            # ========================================
            summaries = self.get_hierarchical_summaries(db, conversation_id)
            
            for summary in summaries:
                summary_tokens = self.count_tokens(summary.summary_text)
                
                if tokens_used + summary_tokens <= tokens_used + budgets["summary"]:
                    # Extract level from prefixed summary text
                    level = "unknown"
                    text = summary.summary_text
                    if text.startswith("["):
                        level_end = text.find("]")
                        if level_end > 0:
                            level = text[1:level_end].lower()
                            text = text[level_end+1:].strip()
                    
                    context["summary_layers"].append({
                        "level": level,
                        "text": text,
                        "range": f"{summary.message_range_start}-{summary.message_range_end}",
                        "tokens": summary_tokens
                    })
                    tokens_used += summary_tokens

            # ========================================
            # TIER 4: ENTITY MEMORY
            # ========================================
            # Check cache first
            cache_key = f"entities_{conversation_id}"
            if cache_key in self._entity_cache:
                context["entity_memory"] = self._entity_cache[cache_key]
            else:
                # Extract entities from working memory
                entities = self.extract_entities(working_msgs)
                self._entity_cache[cache_key] = entities
                context["entity_memory"] = entities

            # ========================================
            # STATISTICS
            # ========================================
            context["total_tokens"] = tokens_used
            context["stats"] = {
                "working_memory_count": len(context["working_memory"]),
                "relevant_memory_count": len(context["relevant_memory"]),
                "summary_count": len(context["summary_layers"]),
                "token_usage_percent": (tokens_used / max_tokens) * 100,
                "token_budget_remaining": max_tokens - tokens_used
            }

            return context

        except Exception as e:
            print(f"Error building smart context: {e}")
            return {
                "working_memory": [],
                "relevant_memory": [],
                "summary_layers": [],
                "entity_memory": {},
                "total_tokens": 0,
                "stats": {}
            }

    # ============================================================
    # PROMPT BUILDING
    # ============================================================
    
    def build_final_prompt(self, context: Dict, user_message: str) -> str:
        """Build the final prompt for the AI using all memory tiers."""
        parts = []
        
        # Macro summaries (highest level overview)
        macro_summaries = [s for s in context["summary_layers"] if s["level"] == "macro"]
        if macro_summaries:
            parts.append("=== CONVERSATION OVERVIEW ===")
            for summary in macro_summaries:
                parts.append(summary["text"])
            parts.append("")
        
        # Mini summaries
        mini_summaries = [s for s in context["summary_layers"] if s["level"] == "mini"]
        if mini_summaries:
            parts.append("=== RECENT CONTEXT SUMMARY ===")
            for summary in mini_summaries[:2]:  # Last 2 mini summaries
                parts.append(summary["text"])
            parts.append("")
        
        # Relevant memories (semantic search)
        if context["relevant_memory"]:
            parts.append("=== RELEVANT PAST CONTEXT ===")
            for mem in context["relevant_memory"]:
                parts.append(f"{mem['role']}: {mem['content']}")
                parts.append(f"  (relevance: {mem['similarity']:.2f})")
            parts.append("")
        
        # Entity memory
        if context.get("entity_memory"):
            entities = context["entity_memory"]
            entity_parts = []
            
            if entities.get("people"):
                entity_parts.append(f"People: {', '.join(entities['people'][:5])}")
            
            if entities.get("preferences"):
                entity_parts.append("User preferences:")
                for pref in entities["preferences"][:3]:
                    entity_parts.append(f"  - {pref}")
            
            if entity_parts:
                parts.append("=== REMEMBERED CONTEXT ===")
                parts.extend(entity_parts)
                parts.append("")
        
        # Working memory (recent conversation)
        if context["working_memory"]:
            parts.append("=== RECENT CONVERSATION ===")
            for mem in context["working_memory"]:
                parts.append(f"{mem['role']}: {mem['content']}")
            parts.append("")
        
        # Current message
        parts.append("=== CURRENT MESSAGE ===")
        parts.append(f"User: {user_message}")
        parts.append("")
        parts.append("Assistant:")
        
        return "\n".join(parts)

    # ============================================================
    # BACKWARD COMPATIBILITY (Old API)
    # ============================================================
    
    def build_context(
        self,
        db: Session,
        conversation_id: str,
        new_message: str,
        max_tokens: Optional[int] = None
    ) -> Dict:
        """
        Old API compatibility - converts to new smart context format.
        """
        smart_context = self.build_smart_context(
            db, conversation_id, new_message, max_tokens
        )
        
        # Convert to old format
        return {
            "summary": "\n".join([s["text"] for s in smart_context["summary_layers"]]),
            "relevant_messages": [
                {"role": m["role"], "content": m["content"], "similarity": m.get("similarity", 0.0)}
                for m in smart_context["relevant_memory"]
            ],
            "recent_messages": [
                {"role": m["role"], "content": m["content"]}
                for m in smart_context["working_memory"]
            ],
            "tokens_used": smart_context["total_tokens"]
        }

    def get_conversation_summary(self, db: Session, conversation_id: str) -> str:
        """Get most recent summary (backward compatibility)."""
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

    async def create_summary_async(
        self,
        db: Session,
        conversation_id: str,
        summarizer_agent,
        start_msg: int,
        end_msg: int
    ) -> Optional[str]:
        """Old API - creates micro-level summary."""
        return await self._create_level_summary(
            db, conversation_id, summarizer_agent, "micro", start_msg, end_msg
        )

    # ============================================================
    # STATISTICS
    # ============================================================
    
    def get_stats(self, db: Session, conversation_id: str) -> Dict:
        """Get comprehensive statistics."""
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
                "cache_size": len(self._embedding_cache),
                "entity_cache_size": len(self._entity_cache)
            }
        except Exception as e:
            print(f"Error getting stats: {e}")
            return {
                "message_count": 0,
                "total_tokens": 0,
                "summary_count": 0,
                "cache_size": 0,
                "entity_cache_size": 0
            }


# Global singleton instance
memory_manager = AdvancedMemoryManager()