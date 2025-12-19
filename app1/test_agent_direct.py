"""
Direct test of the agent to debug the message structure issue.
Run this to see the exact structure of agent responses.
"""
import asyncio
import os
from dotenv import load_dotenv
from database import SessionLocal, init_db
from agent import get_agent_service

load_dotenv()


async def test_agent_response_structure():
    """Test to see the exact structure of agent responses."""
    print("="*60)
    print("AGENT RESPONSE STRUCTURE TEST")
    print("="*60)
    
    # Initialize database
    print("\n1. Initializing database...")
    init_db()
    print("✓ Database initialized")
    
    # Create agent service
    print("\n2. Creating agent service...")
    agent_service = get_agent_service(SessionLocal)
    print("✓ Agent service created")
    
    # Create a test conversation
    print("\n3. Creating test conversation...")
    db = SessionLocal()
    try:
        conv_id = agent_service.create_conversation(db, "test_debug_user", "Debug Test")
        print(f"✓ Conversation created: {conv_id}")
        
        # Test the agent directly
        print("\n4. Testing agent directly...")
        test_prompt = "Hello! This is a test message. Please respond briefly."
        
        print(f"   Prompt: {test_prompt}")
        print("\n   Calling agent...")
        
        try:
            # Call agent directly
            result = await agent_service.agent.run(test_prompt, thread_id=conv_id)
            
            print("\n✓ Agent call successful!")
            print("\n5. Analyzing response structure...")
            print(f"   Type: {type(result)}")
            print(f"   Dir: {[x for x in dir(result) if not x.startswith('_')][:20]}")
            
            # Check for common attributes
            print("\n6. Checking attributes:")
            for attr in ['text', 'content', 'messages', 'data', 'response']:
                if hasattr(result, attr):
                    val = getattr(result, attr)
                    print(f"   ✓ Has '{attr}': {type(val)}")
                    
                    if isinstance(val, str):
                        print(f"      Preview: {val[:100]}...")
                    elif isinstance(val, list):
                        print(f"      Length: {len(val)}")
                        if len(val) > 0:
                            print(f"      First item type: {type(val[0])}")
                            first = val[0]
                            if hasattr(first, '__dict__'):
                                print(f"      First item attrs: {[x for x in dir(first) if not x.startswith('_')][:15]}")
                            if hasattr(first, 'role'):
                                print(f"      First item role type: {type(first.role)}")
                                print(f"      First item role: {first.role}")
                    elif hasattr(val, '__dict__'):
                        print(f"      Object attrs: {[x for x in dir(val) if not x.startswith('_')][:15]}")
                else:
                    print(f"   ✗ No '{attr}'")
            
            # Try to extract text
            print("\n7. Attempting text extraction...")
            extracted = None
            
            if hasattr(result, 'text'):
                extracted = result.text
                print(f"   ✓ Extracted from result.text")
            elif hasattr(result, 'content'):
                if isinstance(result.content, str):
                    extracted = result.content
                    print(f"   ✓ Extracted from result.content (string)")
                elif isinstance(result.content, list):
                    print(f"   Content is list with {len(result.content)} items")
                    for i, item in enumerate(result.content):
                        print(f"      Item {i}: {type(item)}")
                        if hasattr(item, 'text'):
                            print(f"         Has .text: {item.text[:50]}...")
                        if hasattr(item, 'type'):
                            print(f"         Has .type: {item.type}")
                    
                    # Try to extract
                    texts = []
                    for item in result.content:
                        if hasattr(item, 'text'):
                            texts.append(item.text)
                        elif isinstance(item, dict) and 'text' in item:
                            texts.append(item['text'])
                    
                    if texts:
                        extracted = '\n'.join(texts)
                        print(f"   ✓ Extracted from result.content list")
            
            if extracted:
                print(f"\n8. EXTRACTED TEXT:")
                print(f"   {extracted}")
                print(f"\n✓ SUCCESS: Text extracted successfully!")
            else:
                print(f"\n✗ FAILED: Could not extract text")
                print(f"   Result: {result}")
                
        except Exception as e:
            print(f"\n✗ ERROR calling agent: {e}")
            import traceback
            traceback.print_exc()
        
    finally:
        db.close()
        print("\n" + "="*60)


async def test_full_flow():
    """Test the full message processing flow."""
    print("\n" + "="*60)
    print("FULL FLOW TEST")
    print("="*60)
    
    # Create agent service
    agent_service = get_agent_service(SessionLocal)
    
    # Create conversation
    db = SessionLocal()
    try:
        conv_id = agent_service.create_conversation(db, "test_debug_user_2", "Full Flow Test")
        print(f"\n✓ Conversation: {conv_id}")
        
        # Process message
        print("\n✓ Processing message...")
        result = await agent_service.process_message(
            db,
            conv_id,
            "Hello! How are you?"
        )
        
        print("\n✓ RESULT:")
        print(f"   User: {result['user_message']}")
        print(f"   Assistant: {result['assistant_message']}")
        print(f"   Tokens: {result['context_tokens']}")
        
        print("\n✓ SUCCESS: Full flow working!")
        
    except Exception as e:
        print(f"\n✗ ERROR in full flow: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    print("Choose test:")
    print("1. Response Structure Test (debug agent response)")
    print("2. Full Flow Test (test process_message)")
    print("3. Both")
    
    choice = input("\nEnter choice (1-3): ").strip()
    
    if choice == "1":
        asyncio.run(test_agent_response_structure())
    elif choice == "2":
        asyncio.run(test_full_flow())
    elif choice == "3":
        asyncio.run(test_agent_response_structure())
        asyncio.run(test_full_flow())
    else:
        print("Invalid choice")