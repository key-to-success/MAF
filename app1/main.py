# app1/main.py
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
from advanced_memory_manager import memory_manager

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
# #uvicorn main:app --host 0.0.0.0 --port 8000

