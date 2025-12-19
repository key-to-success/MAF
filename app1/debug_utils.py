import json
import logging
from typing import Any
from datetime import datetime

logger = logging.getLogger(__name__)


def inspect_object(obj: Any, name: str = "object", max_depth: int = 3, current_depth: int = 0) -> str:
    """
    Recursively inspect an object and return its structure as a string.
    Useful for debugging unknown object structures.
    """
    indent = "  " * current_depth
    result = [f"{indent}{name} ({type(obj).__name__}):"]
    
    if current_depth >= max_depth:
        result.append(f"{indent}  [max depth reached]")
        return "\n".join(result)
    
    # Handle common types
    if obj is None:
        result.append(f"{indent}  None")
    elif isinstance(obj, (str, int, float, bool)):
        result.append(f"{indent}  {repr(obj)}")
    elif isinstance(obj, (list, tuple)):
        result.append(f"{indent}  length: {len(obj)}")
        if len(obj) > 0:
            result.append(inspect_object(obj[0], f"{name}[0]", max_depth, current_depth + 1))
    elif isinstance(obj, dict):
        result.append(f"{indent}  keys: {list(obj.keys())}")
        for key in list(obj.keys())[:5]:  # Show first 5 keys
            result.append(inspect_object(obj[key], f"{name}['{key}']", max_depth, current_depth + 1))
    else:
        # Custom object - show attributes
        attrs = [a for a in dir(obj) if not a.startswith('_')]
        result.append(f"{indent}  attributes: {attrs[:10]}")  # Show first 10
        
        # Try to show values of common attributes
        for attr in ['text', 'content', 'role', 'id', 'message', 'data']:
            if hasattr(obj, attr):
                val = getattr(obj, attr)
                if not callable(val):
                    result.append(inspect_object(val, f"{name}.{attr}", max_depth, current_depth + 1))
    
    return "\n".join(result)


def log_agent_response(result: Any, context: str = "Agent Response"):
    """
    Log detailed information about an agent response for debugging.
    """
    logger.info(f"\n{'='*60}")
    logger.info(f"{context}")
    logger.info(f"{'='*60}")
    logger.info(f"Type: {type(result)}")
    logger.info(f"Dir: {[x for x in dir(result) if not x.startswith('_')][:20]}")
    
    # Try common attributes
    for attr in ['text', 'content', 'messages', 'data', 'response', 'output']:
        if hasattr(result, attr):
            val = getattr(result, attr)
            logger.info(f"\n{attr}: {type(val)}")
            if isinstance(val, str):
                logger.info(f"  Value: {val[:200]}...")
            elif isinstance(val, list) and len(val) > 0:
                logger.info(f"  Length: {len(val)}")
                logger.info(f"  First item: {inspect_object(val[0], 'item[0]', max_depth=2)}")
            else:
                logger.info(f"  Value: {str(val)[:200]}")
    
    logger.info(f"{'='*60}\n")


def safe_extract_text(obj: Any, fallback: str = "") -> str:
    """
    Safely extract text content from various object structures.
    Returns fallback if no text can be extracted.
    """
    if obj is None:
        return fallback
    
    # String
    if isinstance(obj, str):
        return obj
    
    # Dict
    if isinstance(obj, dict):
        # Try common keys
        for key in ['text', 'content', 'message', 'response', 'output', 'data']:
            if key in obj:
                return safe_extract_text(obj[key], fallback)
        return fallback
    
    # List
    if isinstance(obj, list):
        texts = [safe_extract_text(item, "") for item in obj]
        combined = '\n'.join(t for t in texts if t)
        return combined if combined else fallback
    
    # Object with attributes
    for attr in ['text', 'content', 'message', 'response', 'output', 'data']:
        if hasattr(obj, attr):
            val = getattr(obj, attr)
            if not callable(val):
                extracted = safe_extract_text(val, "")
                if extracted:
                    return extracted
    
    # Last resort: convert to string
    try:
        str_val = str(obj)
        if str_val and str_val != str(type(obj)):
            return str_val
    except:
        pass
    
    return fallback


def log_message_structure(message: Any, label: str = "Message"):
    """
    Log the structure of a message object for debugging.
    """
    logger.info(f"\n{label} Structure:")
    logger.info(inspect_object(message, label, max_depth=3))


def create_debug_snapshot(
    conversation_id: str,
    user_message: str,
    agent_result: Any,
    context: dict,
    error: Exception = None
) -> dict:
    """
    Create a complete debug snapshot for troubleshooting.
    """
    snapshot = {
        "timestamp": datetime.utcnow().isoformat(),
        "conversation_id": conversation_id,
        "user_message": user_message,
        "context": {
            "tokens_used": context.get("tokens_used", 0),
            "recent_count": len(context.get("recent_messages", [])),
            "relevant_count": len(context.get("relevant_messages", [])),
            "has_summary": bool(context.get("summary"))
        },
        "agent_result": {
            "type": str(type(agent_result)),
            "attributes": [x for x in dir(agent_result) if not x.startswith('_')],
            "has_text": hasattr(agent_result, 'text'),
            "has_content": hasattr(agent_result, 'content'),
        }
    }
    
    # Try to extract text
    try:
        snapshot["extracted_text"] = safe_extract_text(agent_result, "[unable to extract]")[:500]
    except Exception as e:
        snapshot["extracted_text"] = f"[extraction error: {e}]"
    
    # Add error info if present
    if error:
        snapshot["error"] = {
            "type": str(type(error)),
            "message": str(error),
            "traceback": str(error.__traceback__) if hasattr(error, '__traceback__') else None
        }
    
    return snapshot


def save_debug_snapshot(snapshot: dict, filename: str = None):
    """
    Save debug snapshot to a JSON file.
    """
    if filename is None:
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"debug_snapshot_{timestamp}.json"
    
    try:
        with open(filename, 'w') as f:
            json.dump(snapshot, f, indent=2, default=str)
        logger.info(f"Debug snapshot saved to {filename}")
    except Exception as e:
        logger.error(f"Failed to save debug snapshot: {e}")


# Quick debug print for development
def debug_print(obj: Any, label: str = "DEBUG"):
    """Simple debug print with inspection."""
    print(f"\n{'='*60}")
    print(f"{label}")
    print(f"{'='*60}")
    print(inspect_object(obj, label, max_depth=2))
    print(f"{'='*60}\n")