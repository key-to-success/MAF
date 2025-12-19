# import os
# import asyncio
# import logging
# from contextlib import asynccontextmanager
# from typing import Optional, List, Annotated

# from fastapi import FastAPI, Depends, HTTPException, status, Request, Query
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.responses import JSONResponse
# from fastapi.exceptions import RequestValidationError
# from sqlalchemy.orm import Session
# from sqlalchemy.exc import SQLAlchemyError
# from sqlalchemy import text
# from pydantic import BaseModel, Field, field_validator
# import uvicorn

# from database import init_db, get_db, SessionLocal, Conversation, Message
# from agent import get_agent_service
# from memory_manager import memory_manager

# # Configure logging
# logging.basicConfig(
#     level=logging.INFO,
#     format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
# )
# logger = logging.getLogger(__name__)

# # Global agent service instance
# agent_service = None


# # ============================================================
# # Application Lifecycle Management
# # ============================================================
# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     """
#     Manage application startup and shutdown with proper resource cleanup.
#     """
#     global agent_service
    
#     # Startup
#     logger.info("Starting application...")
#     try:
#         # Initialize database
#         init_db()
#         logger.info("Database initialized successfully")
        
#         # Create agent service
#         agent_service = get_agent_service(SessionLocal)
#         logger.info("Agent service initialized successfully")
        
#         yield
        
#     finally:
#         # Shutdown
#         logger.info("Shutting down application...")
        
#         # Cleanup agent service resources
#         if agent_service:
#             try:
#                 agent_service.cleanup()
#                 logger.info("Agent service cleaned up")
#             except Exception as e:
#                 logger.error(f"Error during agent cleanup: {e}")
        
#         # Clear memory manager cache
#         try:
#             memory_manager.clear_old_cache()
#             logger.info("Memory manager cache cleared")
#         except Exception as e:
#             logger.error(f"Error clearing cache: {e}")
        
#         logger.info("Application shutdown complete")


# # Initialize FastAPI app with lifespan
# app = FastAPI(
#     title="Microsoft Agent with Memory API",
#     description="AI Agent with long-term memory using Microsoft Agent Framework",
#     version="2.0.0",
#     lifespan=lifespan
# )


# # ============================================================
# # Middleware Configuration
# # ============================================================
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )


# # ============================================================
# # Custom Exception Handlers
# # ============================================================
# @app.exception_handler(RequestValidationError)
# async def validation_exception_handler(request: Request, exc: RequestValidationError):
#     """Handle validation errors with detailed messages."""
#     return JSONResponse(
#         status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
#         content={
#             "error": "Validation Error",
#             "detail": exc.errors(),
#             "body": exc.body
#         }
#     )


# @app.exception_handler(SQLAlchemyError)
# async def sqlalchemy_exception_handler(request: Request, exc: SQLAlchemyError):
#     """Handle database errors gracefully."""
#     logger.error(f"Database error: {exc}")
#     return JSONResponse(
#         status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#         content={
#             "error": "Database Error",
#             "detail": "An error occurred while accessing the database"
#         }
#     )


# @app.exception_handler(Exception)
# async def general_exception_handler(request: Request, exc: Exception):
#     """Handle unexpected errors."""
#     logger.error(f"Unexpected error: {exc}", exc_info=True)
#     return JSONResponse(
#         status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#         content={
#             "error": "Internal Server Error",
#             "detail": str(exc) if os.getenv("DEBUG") == "true" else "An unexpected error occurred"
#         }
#     )


# # ============================================================
# # Request/Response Models with Validation (Pydantic V2)
# # ============================================================
# class CreateConversationRequest(BaseModel):
#     user_id: str = Field(..., min_length=1, max_length=100, description="User identifier")
#     title: Optional[str] = Field(None, max_length=200, description="Conversation title")
    
#     @field_validator('user_id')
#     @classmethod
#     def validate_user_id(cls, v: str) -> str:
#         if not v.strip():
#             raise ValueError("user_id cannot be empty")
#         return v.strip()


# class MessageRequest(BaseModel):
#     conversation_id: str = Field(..., description="Conversation identifier")
#     message: str = Field(..., min_length=1, max_length=10000, description="User message")
    
#     @field_validator('message')
#     @classmethod
#     def validate_message(cls, v: str) -> str:
#         if not v.strip():
#             raise ValueError("message cannot be empty")
#         return v.strip()


# class MessageResponse(BaseModel):
#     conversation_id: str
#     user_message: str
#     assistant_message: str
#     context_tokens: int
#     relevant_count: int
#     recent_count: int
#     timestamp: str


# class ConversationResponse(BaseModel):
#     conversation_id: str
#     title: str
#     created_at: str
#     updated_at: str


# class ConversationListResponse(BaseModel):
#     user_id: str
#     conversations: List[ConversationResponse]
#     count: int


# class HistoryResponse(BaseModel):
#     conversation_id: str
#     messages: List[dict]
#     count: int


# class StatsResponse(BaseModel):
#     conversation_id: str
#     message_count: int
#     total_tokens: int
#     summary_count: int
#     cache_size: int


# class HealthResponse(BaseModel):
#     status: str
#     database: str
#     agent_service: str
#     version: str


# # ============================================================
# # Dependency Injection
# # ============================================================
# def get_agent():
#     """Dependency to get agent service."""
#     if agent_service is None:
#         raise HTTPException(
#             status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
#             detail="Agent service not initialized"
#         )
#     return agent_service


# # ============================================================
# # API Routes
# # ============================================================
# @app.get("/", tags=["General"])
# def root():
#     """Root endpoint with API information."""
#     return {
#         "message": "Microsoft Agent with Memory API",
#         "version": "2.0.0",
#         "status": "running",
#         "endpoints": {
#             "health": "/health",
#             "docs": "/docs",
#             "conversations": "/conversations",
#             "message": "/message"
#         }
#     }


# @app.get("/health", response_model=HealthResponse, tags=["General"])
# async def health_check(db: Session = Depends(get_db)):
#     """
#     Health check endpoint for monitoring and load balancers.
#     """
#     health_status = {
#         "status": "healthy",
#         "database": "unknown",
#         "agent_service": "unknown",
#         "version": "2.0.0"
#     }
    
#     # Check database
#     try:
#         db.execute(text("SELECT 1"))
#         health_status["database"] = "healthy"
#     except Exception as e:
#         logger.error(f"Database health check failed: {e}")
#         health_status["database"] = "unhealthy"
#         health_status["status"] = "unhealthy"
    
#     # Check agent service
#     try:
#         if agent_service is not None:
#             health_status["agent_service"] = "healthy"
#         else:
#             health_status["agent_service"] = "unhealthy"
#             health_status["status"] = "unhealthy"
#     except Exception as e:
#         logger.error(f"Agent service health check failed: {e}")
#         health_status["agent_service"] = "unhealthy"
#         health_status["status"] = "unhealthy"
    
#     if health_status["status"] == "unhealthy":
#         raise HTTPException(
#             status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
#             detail=health_status
#         )
    
#     return health_status


# @app.post(
#     "/conversations",
#     response_model=dict,
#     status_code=status.HTTP_201_CREATED,
#     tags=["Conversations"]
# )
# def create_conversation(
#     request: CreateConversationRequest,
#     db: Session = Depends(get_db),
#     agent: object = Depends(get_agent)
# ):
#     """
#     Create a new conversation for a user.
#     """
#     try:
#         conv_id = agent.create_conversation(
#             db,
#             request.user_id,
#             title=request.title
#         )
        
#         logger.info(f"Created conversation {conv_id} for user {request.user_id}")
        
#         return {
#             "conversation_id": conv_id,
#             "user_id": request.user_id,
#             "title": request.title or "New Conversation",
#             "message": "Conversation created successfully"
#         }
    
#     except Exception as e:
#         logger.error(f"Error creating conversation: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail=f"Failed to create conversation: {str(e)}"
#         )


# @app.get(
#     "/conversations/{user_id}",
#     response_model=ConversationListResponse,
#     tags=["Conversations"]
# )
# def get_conversations(
#     user_id: str,
#     db: Session = Depends(get_db),
#     agent: object = Depends(get_agent)
# ):
#     """
#     Get all conversations for a specific user.
#     """
#     try:
#         conversations = agent.get_user_conversations(db, user_id)
        
#         return {
#             "user_id": user_id,
#             "conversations": conversations,
#             "count": len(conversations)
#         }
    
#     except Exception as e:
#         logger.error(f"Error fetching conversations for user {user_id}: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to fetch conversations"
#         )


# @app.post(
#     "/message",
#     response_model=MessageResponse,
#     tags=["Messages"]
# )
# async def send_message(
#     request: MessageRequest,
#     db: Session = Depends(get_db),
#     agent: object = Depends(get_agent)
# ):
#     """
#     Send a message to the agent and get a response.
#     """
#     try:
#         # Verify conversation exists
#         conv = db.query(Conversation).filter(
#             Conversation.conversation_id == request.conversation_id
#         ).first()
        
#         if not conv:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail=f"Conversation {request.conversation_id} not found"
#             )
        
#         # Process message
#         result = await agent.process_message(
#             db,
#             request.conversation_id,
#             request.message
#         )
        
#         # Add timestamp
#         from datetime import datetime
#         result["timestamp"] = datetime.utcnow().isoformat()
        
#         logger.info(
#             f"Processed message for conversation {request.conversation_id}: "
#             f"{len(request.message)} chars in, {len(result['assistant_message'])} chars out"
#         )
        
#         return result
    
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Error processing message: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail=f"Failed to process message: {str(e)}"
#         )


# @app.get(
#     "/history/{conversation_id}",
#     response_model=HistoryResponse,
#     tags=["Messages"]
# )
# def get_history(
#     conversation_id: str,
#     limit: Annotated[int, Query(ge=1, le=500)] = 50,
#     db: Session = Depends(get_db),
#     agent: object = Depends(get_agent)
# ):
#     """
#     Get conversation history with pagination.
#     """
#     try:
#         # Verify conversation exists
#         conv = db.query(Conversation).filter(
#             Conversation.conversation_id == conversation_id
#         ).first()
        
#         if not conv:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail=f"Conversation {conversation_id} not found"
#             )
        
#         history = agent.get_conversation_history(db, conversation_id, limit)
        
#         return {
#             "conversation_id": conversation_id,
#             "messages": history,
#             "count": len(history)
#         }
    
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Error fetching history: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to fetch conversation history"
#         )


# @app.get(
#     "/stats/{conversation_id}",
#     response_model=StatsResponse,
#     tags=["Analytics"]
# )
# def get_conversation_stats(
#     conversation_id: str,
#     db: Session = Depends(get_db)
# ):
#     """
#     Get statistics for a conversation.
#     """
#     try:
#         # Verify conversation exists
#         conv = db.query(Conversation).filter(
#             Conversation.conversation_id == conversation_id
#         ).first()
        
#         if not conv:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail=f"Conversation {conversation_id} not found"
#             )
        
#         stats = memory_manager.get_stats(db, conversation_id)
#         stats["conversation_id"] = conversation_id
        
#         return stats
    
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Error fetching stats: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to fetch conversation statistics"
#         )


# @app.delete(
#     "/conversations/{conversation_id}",
#     tags=["Conversations"]
# )
# def delete_conversation(
#     conversation_id: str,
#     db: Session = Depends(get_db)
# ):
#     """
#     Delete a conversation and all associated data.
#     """
#     try:
#         conv = db.query(Conversation).filter(
#             Conversation.conversation_id == conversation_id
#         ).first()
        
#         if not conv:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail=f"Conversation {conversation_id} not found"
#             )
        
#         # Delete conversation (cascade will handle related records)
#         db.delete(conv)
#         db.commit()
        
#         logger.info(f"Deleted conversation {conversation_id}")
        
#         return {
#             "message": "Conversation deleted successfully",
#             "conversation_id": conversation_id
#         }
    
#     except HTTPException:
#         raise
#     except Exception as e:
#         db.rollback()
#         logger.error(f"Error deleting conversation: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to delete conversation"
#         )


# @app.patch(
#     "/conversations/{conversation_id}/title",
#     tags=["Conversations"]
# )
# def update_conversation_title(
#     conversation_id: str,
#     title: Annotated[str, Query(min_length=1, max_length=200)],
#     db: Session = Depends(get_db)
# ):
#     """
#     Update the title of a conversation.
#     """
#     try:
#         conv = db.query(Conversation).filter(
#             Conversation.conversation_id == conversation_id
#         ).first()
        
#         if not conv:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail=f"Conversation {conversation_id} not found"
#             )
        
#         conv.title = title.strip()
#         db.commit()
        
#         logger.info(f"Updated title for conversation {conversation_id}")
        
#         return {
#             "message": "Title updated successfully",
#             "conversation_id": conversation_id,
#             "title": title.strip()
#         }
    
#     except HTTPException:
#         raise
#     except Exception as e:
#         db.rollback()
#         logger.error(f"Error updating conversation title: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to update conversation title"
#         )


# @app.post(
#     "/conversations/{conversation_id}/summarize",
#     tags=["Analytics"]
# )
# async def force_summarize(
#     conversation_id: str,
#     db: Session = Depends(get_db),
#     agent: object = Depends(get_agent)
# ):
#     """
#     Force creation of a summary for a conversation.
#     """
#     try:
#         conv = db.query(Conversation).filter(
#             Conversation.conversation_id == conversation_id
#         ).first()
        
#         if not conv:
#             raise HTTPException(
#                 status_code=status.HTTP_404_NOT_FOUND,
#                 detail=f"Conversation {conversation_id} not found"
#             )
        
#         # Get message count
#         total_msgs = db.query(Message).filter(
#             Message.conversation_id == conversation_id
#         ).count()
        
#         if total_msgs < 5:
#             raise HTTPException(
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 detail="Not enough messages to summarize (minimum 5)"
#             )
        
#         # Create summary
#         start = max(0, total_msgs - memory_manager.summary_interval)
#         summary = await memory_manager.create_summary_async(
#             db, conversation_id, agent.summarizer_agent, start, total_msgs
#         )
        
#         if not summary:
#             raise HTTPException(
#                 status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#                 detail="Failed to create summary"
#             )
        
#         logger.info(f"Created summary for conversation {conversation_id}")
        
#         return {
#             "message": "Summary created successfully",
#             "conversation_id": conversation_id,
#             "summary": summary,
#             "messages_summarized": total_msgs - start
#         }
    
#     except HTTPException:
#         raise
#     except Exception as e:
#         logger.error(f"Error creating summary: {e}")
#         raise HTTPException(
#             status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
#             detail="Failed to create summary"
#         )


# # ============================================================
# # Application Entry Point
# # ============================================================
# if __name__ == "__main__":
#     # Configuration from environment
#     host = os.getenv("HOST", "0.0.0.0")
#     port = int(os.getenv("PORT", "8000"))
#     reload = os.getenv("RELOAD", "true").lower() == "true"
#     workers = int(os.getenv("WORKERS", "1"))
    
#     uvicorn.run(
#         "main:app",
#         host=host,
#         port=port,
#         reload=reload,
#         workers=workers if not reload else 1,  # Workers > 1 not compatible with reload
#         log_level="info"
#     )

# import os
# import asyncio
# import logging
# from contextlib import asynccontextmanager
# from typing import Optional, List, Annotated

# from fastapi import FastAPI, Depends, HTTPException, status, Request, Query
# from fastapi.middleware.cors import CORSMiddleware
# from fastapi.responses import JSONResponse
# from fastapi.exceptions import RequestValidationError

# from sqlalchemy.orm import Session
# from sqlalchemy.exc import SQLAlchemyError
# from sqlalchemy import text

# from pydantic import BaseModel, Field, field_validator
# import uvicorn

# from database import init_db, get_db, SessionLocal, Conversation, Message
# from agent import get_agent_service
# from memory_manager import memory_manager

# # ------------------------------------------------------------
# # LOGGING
# # ------------------------------------------------------------
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# agent_service = None


# # ------------------------------------------------------------
# # LIFECYCLE MANAGEMENT
# # ------------------------------------------------------------
# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     global agent_service

#     logger.info("Starting application...")

#     try:
#         init_db()
#         logger.info("Database initialized successfully")

#         agent_service = get_agent_service(SessionLocal)
#         logger.info("Agent service initialized successfully")

#         yield

#     finally:
#         logger.info("Shutting down application...")

#         if agent_service:
#             try:
#                 agent_service.cleanup()
#                 logger.info("Agent cleanup complete")
#             except Exception as e:
#                 logger.error(f"Agent cleanup error: {e}")

#         try:
#             memory_manager.clear_old_cache()
#         except Exception as e:
#             logger.error(f"Error clearing cache: {e}")

#         logger.info("Shutdown complete")


# app = FastAPI(
#     title="Microsoft Agent with Memory API",
#     version="2.0.0",
#     lifespan=lifespan,
# )


# # ------------------------------------------------------------
# # MIDDLEWARE
# # ------------------------------------------------------------
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )


# # ------------------------------------------------------------
# # UNIFIED VALIDATION ERROR HANDLER (Option A)
# # ------------------------------------------------------------
# @app.exception_handler(RequestValidationError)
# async def validation_exception_handler(request: Request, exc: RequestValidationError):
#     """
#     Returns clean unified error JSON response (Option A).
#     """
#     errors = []
#     for err in exc.errors():
#         field = ".".join(str(x) for x in err.get("loc", []))
#         msg = err.get("msg", "Invalid value")

#         # Clean ctx (remove ValueError)
#         ctx_msg = ""
#         if "ctx" in err and isinstance(err["ctx"].get("error"), Exception):
#             ctx_msg = str(err["ctx"]["error"])
#         elif "ctx" in err and "error" in err["ctx"]:
#             ctx_msg = str(err["ctx"]["error"])

#         if ctx_msg and ctx_msg != msg:
#             msg = ctx_msg

#         errors.append({
#             "field": field,
#             "msg": msg
#         })

#     return JSONResponse(
#         status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
#         content={
#             "error": "Validation Error",
#             "detail": errors
#         }
#     )


# # ------------------------------------------------------------
# # SQLAlchemy Error Handler
# # ------------------------------------------------------------
# @app.exception_handler(SQLAlchemyError)
# async def sqlalchemy_exception_handler(request, exc: SQLAlchemyError):
#     return JSONResponse(
#         status_code=500,
#         content={"error": "Database Error", "detail": "DB operation failed"}
#     )


# # ------------------------------------------------------------
# # Catch-All Error Handler
# # ------------------------------------------------------------
# @app.exception_handler(Exception)
# async def general_exception_handler(request, exc: Exception):
#     logger.error(f"Unexpected error: {exc}", exc_info=True)

#     return JSONResponse(
#         status_code=500,
#         content={
#             "error": "Internal Server Error",
#             "detail": "An unexpected error occurred"
#         }
#     )


# # ------------------------------------------------------------
# # REQUEST MODELS
# # ------------------------------------------------------------
# class CreateConversationRequest(BaseModel):
#     user_id: str = Field(..., min_length=1, max_length=100)
#     title: Optional[str] = None

#     @field_validator("user_id")
#     def validate_user_id(cls, v):
#         if not v.strip():
#             raise ValueError("user_id cannot be empty")
#         return v.strip()


# class MessageRequest(BaseModel):
#     conversation_id: str
#     message: str = Field(..., min_length=1, max_length=10000)

#     @field_validator("message")
#     def validate_message(cls, v):
#         if not v.strip():
#             raise ValueError("message cannot be empty")
#         return v.strip()


# class MessageResponse(BaseModel):
#     conversation_id: str
#     user_message: str
#     assistant_message: str
#     context_tokens: int
#     relevant_count: int
#     recent_count: int
#     timestamp: str


# class ConversationResponse(BaseModel):
#     conversation_id: str
#     title: str
#     created_at: str
#     updated_at: str


# class ConversationListResponse(BaseModel):
#     user_id: str
#     conversations: List[ConversationResponse]
#     count: int


# class HistoryResponse(BaseModel):
#     conversation_id: str
#     messages: List[dict]
#     count: int


# class StatsResponse(BaseModel):
#     conversation_id: str
#     message_count: int
#     total_tokens: int
#     summary_count: int
#     cache_size: int


# class HealthResponse(BaseModel):
#     status: str
#     database: str
#     agent_service: str
#     version: str


# # ------------------------------------------------------------
# # DEPENDENCIES
# # ------------------------------------------------------------
# def get_agent():
#     if agent_service is None:
#         raise HTTPException(503, "Agent service not initialized")
#     return agent_service


# # ------------------------------------------------------------
# # ENDPOINTS
# # ------------------------------------------------------------

# @app.get("/", tags=["General"])
# def root():
#     return {
#         "message": "Microsoft Agent with Memory API",
#         "version": "2.0.0",
#         "status": "running"
#     }


# @app.get("/health", response_model=HealthResponse)
# async def health_check(db: Session = Depends(get_db)):
#     status_obj = {
#         "status": "healthy",
#         "database": "healthy",
#         "agent_service": "healthy",
#         "version": "2.0.0",
#     }

#     try:
#         db.execute(text("SELECT 1"))
#     except Exception:
#         status_obj["database"] = "unhealthy"
#         status_obj["status"] = "unhealthy"

#     if agent_service is None:
#         status_obj["agent_service"] = "unhealthy"
#         status_obj["status"] = "unhealthy"

#     if status_obj["status"] == "unhealthy":
#         raise HTTPException(503, status_obj)

#     return status_obj


# @app.post("/conversations", status_code=201)
# def create_conversation(
#     request: CreateConversationRequest,
#     db: Session = Depends(get_db),
#     agent=Depends(get_agent)
# ):
#     try:
#         conv_id = agent.create_conversation(db, request.user_id, request.title)
#         return {
#             "conversation_id": conv_id,
#             "user_id": request.user_id,
#             "title": request.title or "New Conversation",
#             "message": "Conversation created successfully"
#         }
#     except Exception as e:
#         raise HTTPException(500, f"Failed to create conversation: {e}")


# @app.get("/conversations/{user_id}", response_model=ConversationListResponse)
# def get_conversations(user_id: str, db: Session = Depends(get_db), agent=Depends(get_agent)):
#     conversations = agent.get_user_conversations(db, user_id)
#     return {"user_id": user_id, "conversations": conversations, "count": len(conversations)}


# @app.post("/message", response_model=MessageResponse)
# async def send_message(request: MessageRequest, db: Session = Depends(get_db), agent=Depends(get_agent)):
#     conv = db.query(Conversation).filter_by(conversation_id=request.conversation_id).first()
#     if not conv:
#         raise HTTPException(404, f"Conversation {request.conversation_id} not found")

#     result = await agent.process_message(db, request.conversation_id, request.message)

#     from datetime import datetime
#     result["timestamp"] = datetime.utcnow().isoformat()

#     return result


# @app.get("/history/{conversation_id}", response_model=HistoryResponse)
# def get_history(conversation_id: str, limit: Annotated[int, Query(ge=1, le=500)] = 50,
#                 db: Session = Depends(get_db), agent=Depends(get_agent)):

#     conv = db.query(Conversation).filter_by(conversation_id=conversation_id).first()
#     if not conv:
#         raise HTTPException(404, f"Conversation {conversation_id} not found")

#     msgs = agent.get_conversation_history(db, conversation_id, limit)
#     return {"conversation_id": conversation_id, "messages": msgs, "count": len(msgs)}


# @app.get("/stats/{conversation_id}", response_model=StatsResponse)
# def get_stats(conversation_id: str, db: Session = Depends(get_db)):
#     conv = db.query(Conversation).filter_by(conversation_id=conversation_id).first()
#     if not conv:
#         raise HTTPException(404, f"Conversation {conversation_id} not found")

#     s = memory_manager.get_stats(db, conversation_id)
#     s["conversation_id"] = conversation_id
#     return s


# @app.delete("/conversations/{conversation_id}")
# def delete_conversation(conversation_id: str, db: Session = Depends(get_db)):
#     conv = db.query(Conversation).filter_by(conversation_id=conversation_id).first()
#     if not conv:
#         raise HTTPException(404, "Conversation not found")

#     db.delete(conv)
#     db.commit()

#     return {"message": "Conversation deleted", "conversation_id": conversation_id}


# @app.patch("/conversations/{conversation_id}/title")
# def update_conversation_title(conversation_id: str, title: Annotated[str, Query(min_length=1, max_length=200)],
#                               db: Session = Depends(get_db)):

#     conv = db.query(Conversation).filter_by(conversation_id=conversation_id).first()
#     if not conv:
#         raise HTTPException(404, "Conversation not found")

#     conv.title = title.strip()
#     db.commit()

#     return {"message": "Title updated", "title": conv.title}


# @app.post("/conversations/{conversation_id}/summarize")
# async def force_summarize(conversation_id: str,
#                           db: Session = Depends(get_db),
#                           agent=Depends(get_agent)):

#     conv = db.query(Conversation).filter_by(conversation_id=conversation_id).first()
#     if not conv:
#         raise HTTPException(404, "Conversation not found")

#     total_msgs = db.query(Message).filter_by(conversation_id=conversation_id).count()

#     if total_msgs < 5:
#         raise HTTPException(400, "Not enough messages to summarize")

#     start = max(0, total_msgs - memory_manager.summary_interval)
#     summary = await memory_manager.create_summary_async(
#         db, conversation_id, agent.summarizer_agent, start, total_msgs
#     )

#     if not summary:
#         raise HTTPException(500, "Summary failed")

#     return {
#         "message": "Summary created",
#         "conversation_id": conversation_id,
#         "summary": summary,
#         "messages_summarized": total_msgs - start
#     }
    
# class LoginRequest(BaseModel):
#     username: str
#     password: str

# from models import User

# @app.post("/login")
# def login(req: LoginRequest, db=Depends(get_db)):
#     user = db.query(User).filter(User.username == req.username).first()

#     if not user or not user.verify_password(req.password):
#         raise HTTPException(status_code=401, detail="Invalid username or password")

#     return {
#         "success": True,
#         "user_id": user.username
#     }


# # ------------------------------------------------------------
# # ENTRY POINT
# # ------------------------------------------------------------
# if __name__ == "__main__":
#     uvicorn.run(
#         "main:app",
#         host=os.getenv("HOST", "0.0.0.0"),
#         port=int(os.getenv("PORT", 8000)),
#         reload=False,
#         # reload=os.getenv("RELOAD", "true") == "true",
#         reload_excludes=["react-chat-ui", "node_modules", ".vite", "dist"],
#         log_level="info"
#     )
# #uvicorn main:app --host 0.0.0.0 --port 8000

import os
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional, List, Annotated

from fastapi import FastAPI, Depends, HTTPException, status, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import text

from pydantic import BaseModel, Field, field_validator
import uvicorn

from database import init_db, get_db, SessionLocal, Conversation, Message
from database import User  
from agent import get_agent_service
from memory_manager import memory_manager

# ------------------------------------------------------------
# LOGGING
# ------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

agent_service = None


# ------------------------------------------------------------
# LIFECYCLE MANAGEMENT
# ------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    global agent_service

    logger.info("Starting application...")

    try:
        init_db()
        logger.info("Database initialized successfully")

        agent_service = get_agent_service(SessionLocal)
        logger.info("Agent service initialized successfully")

        yield

    finally:
        logger.info("Shutting down application...")

        if agent_service:
            try:
                agent_service.cleanup()
                logger.info("Agent cleanup complete")
            except Exception as e:
                logger.error(f"Agent cleanup error: {e}")

        try:
            memory_manager.clear_old_cache()
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")

        logger.info("Shutdown complete")


app = FastAPI(
    title="Microsoft Agent with Memory API",
    version="2.0.0",
    lifespan=lifespan,
)


# ------------------------------------------------------------
# MIDDLEWARE
# ------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------
# ERROR HANDLERS
# ------------------------------------------------------------
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        field = ".".join(str(x) for x in err.get("loc", []))
        msg = err.get("msg", "Invalid value")
        errors.append({"field": field, "msg": msg})

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": "Validation Error", "detail": errors},
    )


@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request, exc: SQLAlchemyError):
    return JSONResponse(
        status_code=500,
        content={"error": "Database Error", "detail": "DB operation failed"},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc: Exception):
    logger.error(f"Unexpected error: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"error": "Internal Server Error", "detail": "Unexpected error occurred"},
    )


# ------------------------------------------------------------
# REQUEST MODELS
# ------------------------------------------------------------
class CreateConversationRequest(BaseModel):
    user_id: str = Field(..., min_length=1)
    title: Optional[str] = None


class MessageRequest(BaseModel):
    conversation_id: str
    message: str = Field(..., min_length=1)


class MessageResponse(BaseModel):
    conversation_id: str
    user_message: str
    assistant_message: str
    context_tokens: int
    relevant_count: int
    recent_count: int
    timestamp: str


class ConversationResponse(BaseModel):
    conversation_id: str
    title: str
    created_at: str
    updated_at: str


class ConversationListResponse(BaseModel):
    user_id: str
    conversations: List[ConversationResponse]
    count: int


class HistoryResponse(BaseModel):
    conversation_id: str
    messages: List[dict]
    count: int


class StatsResponse(BaseModel):
    conversation_id: str
    message_count: int
    total_tokens: int
    summary_count: int
    cache_size: int


# Login model
class LoginRequest(BaseModel):
    username: str
    password: str


# Delete model
class DeleteConversationRequest(BaseModel):
    user_id: str


# ------------------------------------------------------------
# DEPENDENCIES
# ------------------------------------------------------------
def get_agent():
    if agent_service is None:
        raise HTTPException(503, "Agent service not initialized")
    return agent_service


# ------------------------------------------------------------
# ENDPOINTS
# ------------------------------------------------------------

@app.get("/")
def root():
    return {"message": "Agent API running", "version": "2.0.0"}


@app.post("/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == req.username).first()

    if not user or not user.verify_password(req.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    return {"success": True, "user_id": user.username}


@app.post("/conversations", status_code=201)
def create_conversation(
    request: CreateConversationRequest,
    db: Session = Depends(get_db),
    agent=Depends(get_agent)
):
    try:
        conv_id = agent.create_conversation(db, request.user_id, request.title)
        return {
            "conversation_id": conv_id,
            "user_id": request.user_id,
            "title": request.title or "New Conversation",
            "message": "Conversation created successfully"
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to create conversation: {e}")


@app.get("/conversations/{user_id}", response_model=ConversationListResponse)
def get_conversations(user_id: str, db: Session = Depends(get_db), agent=Depends(get_agent)):
    conversations = agent.get_user_conversations(db, user_id)
    return {"user_id": user_id, "conversations": conversations, "count": len(conversations)}


@app.post("/message", response_model=MessageResponse)
async def send_message(request: MessageRequest, db: Session = Depends(get_db), agent=Depends(get_agent)):

    conv = db.query(Conversation).filter_by(conversation_id=request.conversation_id).first()
    if not conv:
        raise HTTPException(404, "Conversation not found")

    # Process message with memory & LLM
    result = await agent.process_message(db, request.conversation_id, request.message)

    # Auto title if this is the first message
    message_count = db.query(Message).filter_by(conversation_id=request.conversation_id).count()
    if message_count == 1:
        short_title = request.message[:40] + ("..." if len(request.message) > 40 else "")
        conv.title = short_title
        db.commit()

    from datetime import datetime
    result["timestamp"] = datetime.utcnow().isoformat()

    return result



@app.get("/history/{conversation_id}", response_model=HistoryResponse)
def get_history(conversation_id: str, limit: Annotated[int, Query(ge=1, le=500)] = 50,
                db: Session = Depends(get_db), agent=Depends(get_agent)):

    conv = db.query(Conversation).filter_by(conversation_id=conversation_id).first()
    if not conv:
        raise HTTPException(404, "Conversation not found")

    msgs = agent.get_conversation_history(db, conversation_id, limit)
    return {"conversation_id": conversation_id, "messages": msgs, "count": len(msgs)}


@app.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    req: DeleteConversationRequest,
    db: Session = Depends(get_db)
):
    conv = db.query(Conversation).filter_by(
        conversation_id=conversation_id,
        user_id=req.user_id
    ).first()

    if not conv:
        raise HTTPException(404, "Conversation not found or not owned by this user")

    db.delete(conv)
    db.commit()

    return {"message": "Conversation deleted", "conversation_id": conversation_id}


@app.get("/stats/{conversation_id}", response_model=StatsResponse)
def get_stats(conversation_id: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter_by(conversation_id=conversation_id).first()
    if not conv:
        raise HTTPException(404, "Conversation not found")

    stats = memory_manager.get_stats(db, conversation_id)
    stats["conversation_id"] = conversation_id
    return stats


# ------------------------------------------------------------
# ENTRY POINT
# ------------------------------------------------------------
if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", 8000)),
        reload=False,
        log_level="info"
    )


