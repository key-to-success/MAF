import requests
import json
import time
from typing import Optional, Dict, Any
from datetime import datetime
import sys

BASE_URL = "http://localhost:8000"


class Colors:
    """ANSI color codes for terminal output"""
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    END = '\033[0m'
    BOLD = '\033[1m'


def print_colored(message: str, color: str = Colors.END):
    """Print colored message to terminal"""
    print(f"{color}{message}{Colors.END}")


def safe_print_agent_response(result: Dict[str, Any]) -> Optional[str]:
    """
    Safely extract and display agent response.
    Handles both success and error responses.
    """
    if "assistant_message" not in result:
        print_colored("❌ API Error Response:", Colors.RED)
        print(json.dumps(result, indent=2))
        return None

    return result["assistant_message"]


def check_api_health() -> bool:
    """Check if the API is running and healthy"""
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print_colored(f"✓ API is healthy: {data['status']}", Colors.GREEN)
            print(f"  Database: {data['database']}")
            print(f"  Agent Service: {data['agent_service']}")
            return True
        else:
            print_colored(f"❌ API unhealthy: {response.status_code}", Colors.RED)
            return False
    except requests.exceptions.ConnectionError:
        print_colored("❌ Cannot connect to API. Is it running?", Colors.RED)
        print(f"   Try: python main.py")
        return False
    except Exception as e:
        print_colored(f"❌ Health check failed: {e}", Colors.RED)
        return False


def test_basic_flow():
    """Test basic conversation flow"""
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST 1: Basic Conversation Flow", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    try:
        # 1. Create conversation with title
        print_colored("\n1. Creating new conversation...", Colors.CYAN)
        response = requests.post(
            f"{BASE_URL}/conversations",
            json={
                "user_id": "test_user_123",
                "title": "Python Project Discussion"
            }
        )
        response.raise_for_status()
        data = response.json()
        conversation_id = data["conversation_id"]
        print_colored(f"✓ Conversation created: {conversation_id}", Colors.GREEN)
        print(f"  Title: {data['title']}")

        # 2. First message
        print_colored("\n2. Sending first message about Python...", Colors.CYAN)
        response = requests.post(
            f"{BASE_URL}/message",
            json={
                "conversation_id": conversation_id,
                "message": "I'm working on a Python project called agent.py. "
                           "Can you help me understand how to structure it?"
            }
        )
        response.raise_for_status()
        result = response.json()

        assistant_message = safe_print_agent_response(result)
        if assistant_message is None:
            return None

        print(f"\nUser: I'm working on a Python project called agent.py...")
        print(f"Agent: {assistant_message[:200]}...")
        print(f"\nContext: {result['context_tokens']} tokens, "
              f"{result['recent_count']} recent, {result['relevant_count']} relevant")

        time.sleep(1)

        # 3. Follow-up message
        print_colored("\n3. Asking follow-up question...", Colors.CYAN)
        response = requests.post(
            f"{BASE_URL}/message",
            json={
                "conversation_id": conversation_id,
                "message": "What classes should I add to agent.py for memory management?"
            }
        )
        response.raise_for_status()
        result = response.json()

        assistant_message = safe_print_agent_response(result)
        if assistant_message is None:
            return None

        print("\nUser: What classes should I add for memory management?")
        print(f"Agent: {assistant_message[:200]}...")

        print_colored("\n✓ Basic conversation flow successful!", Colors.GREEN)
        return conversation_id

    except requests.exceptions.RequestException as e:
        print_colored(f"❌ Request failed: {e}", Colors.RED)
        return None
    except Exception as e:
        print_colored(f"❌ Test failed: {e}", Colors.RED)
        return None


def test_semantic_memory(conversation_id: str):
    """Test semantic memory retrieval"""
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST 2: Semantic Memory Retrieval", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    try:
        # Add messages on different topics
        topics = [
            "I also need help with database design. Should I use PostgreSQL or SQLite?",
            "What about API design? REST or GraphQL?",
            "I'm thinking about deployment. Should I use Docker?",
        ]

        print_colored("\nAdding messages on various topics...", Colors.CYAN)
        for i, msg in enumerate(topics, 1):
            print(f"  {i}. {msg[:50]}...")
            response = requests.post(
                f"{BASE_URL}/message",
                json={
                    "conversation_id": conversation_id,
                    "message": msg
                }
            )
            response.raise_for_status()
            time.sleep(0.5)

        # Test semantic retrieval
        print_colored("\n✓ Messages added. Testing semantic retrieval...", Colors.CYAN)
        response = requests.post(
            f"{BASE_URL}/message",
            json={
                "conversation_id": conversation_id,
                "message": "Going back to agent.py - can you remind me what we discussed about its structure?"
            }
        )
        response.raise_for_status()
        result = response.json()

        assistant_message = safe_print_agent_response(result)
        if assistant_message is None:
            return False

        print("\nUser: Going back to agent.py - remind me what we discussed?")
        print(f"\nAgent: {assistant_message[:300]}...")
        print(f"\n✓ Retrieved {result['relevant_count']} relevant messages")
        print(f"✓ Recent context: {result['recent_count']} messages")
        
        if result['relevant_count'] > 0:
            print_colored("✓ Semantic memory working correctly!", Colors.GREEN)
            return True
        else:
            print_colored("⚠ Warning: No relevant messages retrieved", Colors.YELLOW)
            return False

    except Exception as e:
        print_colored(f"❌ Semantic memory test failed: {e}", Colors.RED)
        return False


def test_conversation_management():
    """Test conversation listing and history"""
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST 3: Conversation Management", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    try:
        # Get all conversations
        print_colored("\n1. Fetching all user conversations...", Colors.CYAN)
        response = requests.get(f"{BASE_URL}/conversations/test_user_123")
        response.raise_for_status()
        data = response.json()

        print(f"✓ Found {data['count']} conversation(s)")
        for conv in data['conversations']:
            print(f"\n  📝 {conv['title']}")
            print(f"     ID: {conv['conversation_id']}")
            print(f"     Created: {conv['created_at'][:19]}")
            print(f"     Updated: {conv['updated_at'][:19]}")

        if data['count'] == 0:
            print_colored("⚠ No conversations found", Colors.YELLOW)
            return False

        # Get history for first conversation
        conversation_id = data['conversations'][0]['conversation_id']
        print_colored(f"\n2. Fetching history for conversation...", Colors.CYAN)
        response = requests.get(f"{BASE_URL}/history/{conversation_id}?limit=10")
        response.raise_for_status()
        history = response.json()

        print(f"✓ Retrieved {history['count']} messages")
        print("\nRecent messages:")
        for msg in history['messages'][-5:]:
            role_color = Colors.BLUE if msg['role'] == 'user' else Colors.GREEN
            print_colored(f"  {msg['role']}: {msg['content'][:80]}...", role_color)

        print_colored("\n✓ Conversation management working!", Colors.GREEN)
        return True

    except Exception as e:
        print_colored(f"❌ Conversation management test failed: {e}", Colors.RED)
        return False


def test_conversation_stats():
    """Test conversation statistics endpoint"""
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST 4: Conversation Statistics", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    try:
        # Get a conversation
        response = requests.get(f"{BASE_URL}/conversations/test_user_123")
        response.raise_for_status()
        data = response.json()

        if data['count'] == 0:
            print_colored("⚠ No conversations to test", Colors.YELLOW)
            return False

        conversation_id = data['conversations'][0]['conversation_id']

        # Get stats
        print_colored(f"\nFetching stats for conversation...", Colors.CYAN)
        response = requests.get(f"{BASE_URL}/stats/{conversation_id}")
        response.raise_for_status()
        stats = response.json()

        print("\n📊 Statistics:")
        print(f"  Messages: {stats['message_count']}")
        print(f"  Total Tokens: {stats['total_tokens']}")
        print(f"  Summaries: {stats['summary_count']}")
        print(f"  Cache Size: {stats['cache_size']}")

        print_colored("\n✓ Statistics endpoint working!", Colors.GREEN)
        return True

    except Exception as e:
        print_colored(f"❌ Statistics test failed: {e}", Colors.RED)
        return False


def test_title_update():
    """Test conversation title update"""
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST 5: Update Conversation Title", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    try:
        # Get a conversation
        response = requests.get(f"{BASE_URL}/conversations/test_user_123")
        response.raise_for_status()
        data = response.json()

        if data['count'] == 0:
            print_colored("⚠ No conversations to test", Colors.YELLOW)
            return False

        conversation_id = data['conversations'][0]['conversation_id']
        old_title = data['conversations'][0]['title']

        # Update title
        new_title = f"Updated Title - {datetime.now().strftime('%H:%M:%S')}"
        print(f"\nUpdating title:")
        print(f"  Old: {old_title}")
        print(f"  New: {new_title}")

        response = requests.patch(
            f"{BASE_URL}/conversations/{conversation_id}/title",
            params={"title": new_title}
        )
        response.raise_for_status()
        result = response.json()

        print_colored(f"\n✓ Title updated successfully!", Colors.GREEN)
        print(f"  {result['message']}")

        return True

    except Exception as e:
        print_colored(f"❌ Title update test failed: {e}", Colors.RED)
        return False


def test_day2_scenario():
    """Test returning to a conversation the next day"""
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST 6: Day 2 Scenario - Memory Persistence", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    try:
        # Get existing conversations
        response = requests.get(f"{BASE_URL}/conversations/test_user_123")
        response.raise_for_status()
        conversations = response.json().get("conversations", [])

        if not conversations:
            print_colored("❌ No conversations found. Run basic tests first!", Colors.RED)
            return False

        conversation_id = conversations[0]["conversation_id"]
        print(f"\n📂 Opening conversation: {conversations[0]['title']}")
        print(f"   Last updated: {conversations[0]['updated_at'][:19]}")

        # Send message referencing old discussion
        print_colored("\nSending message referencing old discussion...", Colors.CYAN)
        response = requests.post(
            f"{BASE_URL}/message",
            json={
                "conversation_id": conversation_id,
                "message": "Hey! Remember we talked about agent.py earlier? "
                           "I want to add error handling now. What do you suggest?"
            }
        )
        response.raise_for_status()
        result = response.json()

        assistant_message = safe_print_agent_response(result)
        if assistant_message is None:
            return False

        print("\nUser: Hey! Remember we talked about agent.py earlier?...")
        print(f"\nAgent: {assistant_message[:400]}...")
        print(f"\n📊 Context loaded:")
        print(f"   Relevant messages: {result['relevant_count']}")
        print(f"   Recent messages: {result['recent_count']}")
        print(f"   Total tokens: {result['context_tokens']}")

        if result['relevant_count'] > 0:
            print_colored("\n✓ Agent remembered the conversation!", Colors.GREEN)
            return True
        else:
            print_colored("\n⚠ No relevant messages found", Colors.YELLOW)
            return False

    except Exception as e:
        print_colored(f"❌ Day 2 scenario test failed: {e}", Colors.RED)
        return False


def test_error_handling():
    """Test error handling for invalid requests"""
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST 7: Error Handling", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    tests_passed = 0
    tests_total = 0

    # Test 1: Invalid conversation ID
    tests_total += 1
    print_colored("\n1. Testing invalid conversation ID...", Colors.CYAN)
    try:
        response = requests.post(
            f"{BASE_URL}/message",
            json={
                "conversation_id": "invalid-conversation-id",
                "message": "Test message"
            }
        )
        if response.status_code == 404:
            print_colored("✓ Correctly returned 404 for invalid conversation", Colors.GREEN)
            tests_passed += 1
        else:
            print_colored(f"⚠ Expected 404, got {response.status_code}", Colors.YELLOW)
    except Exception as e:
        print_colored(f"❌ Test failed: {e}", Colors.RED)

    # Test 2: Empty message
    tests_total += 1
    print_colored("\n2. Testing empty message...", Colors.CYAN)
    try:
        response = requests.post(
            f"{BASE_URL}/conversations",
            json={"user_id": "test_error_user"}
        )
        conv_id = response.json()["conversation_id"]

        response = requests.post(
            f"{BASE_URL}/message",
            json={
                "conversation_id": conv_id,
                "message": "   "  # Only whitespace
            }
        )
        if response.status_code == 422:
            print_colored("✓ Correctly rejected empty message", Colors.GREEN)
            tests_passed += 1
        else:
            print_colored(f"⚠ Expected 422, got {response.status_code}", Colors.YELLOW)
    except Exception as e:
        print_colored(f"❌ Test failed: {e}", Colors.RED)

    # Test 3: Invalid user_id
    tests_total += 1
    print_colored("\n3. Testing empty user_id...", Colors.CYAN)
    try:
        response = requests.post(
            f"{BASE_URL}/conversations",
            json={"user_id": "   "}  # Only whitespace
        )
        if response.status_code == 422:
            print_colored("✓ Correctly rejected empty user_id", Colors.GREEN)
            tests_passed += 1
        else:
            print_colored(f"⚠ Expected 422, got {response.status_code}", Colors.YELLOW)
    except Exception as e:
        print_colored(f"❌ Test failed: {e}", Colors.RED)

    print(f"\n📊 Error handling: {tests_passed}/{tests_total} tests passed")
    return tests_passed == tests_total


def run_all_tests():
    """Run complete test suite"""
    print_colored("\n" + "=" * 60, Colors.BOLD)
    print_colored("MICROSOFT AGENT WITH MEMORY - FULL TEST SUITE", Colors.BOLD)
    print_colored("=" * 60 + "\n", Colors.BOLD)

    # Health check first
    if not check_api_health():
        print_colored("\n❌ API is not accessible. Exiting.", Colors.RED)
        return False

    results = {}
    
    # Run tests
    conversation_id = test_basic_flow()
    results['Basic Flow'] = conversation_id is not None
    
    if conversation_id:
        results['Semantic Memory'] = test_semantic_memory(conversation_id)
    else:
        results['Semantic Memory'] = False
        print_colored("\n⚠ Skipping semantic memory test (no conversation)", Colors.YELLOW)
    
    results['Conversation Management'] = test_conversation_management()
    results['Statistics'] = test_conversation_stats()
    results['Title Update'] = test_title_update()
    results['Day 2 Scenario'] = test_day2_scenario()
    results['Error Handling'] = test_error_handling()

    # Summary
    print_colored("\n" + "=" * 60, Colors.HEADER)
    print_colored("TEST SUMMARY", Colors.HEADER)
    print_colored("=" * 60, Colors.HEADER)

    passed = sum(results.values())
    total = len(results)

    for test_name, passed_test in results.items():
        status = "✓ PASS" if passed_test else "✗ FAIL"
        color = Colors.GREEN if passed_test else Colors.RED
        print_colored(f"{status:10} | {test_name}", color)

    print("\n" + "-" * 60)
    print_colored(f"TOTAL: {passed}/{total} tests passed", 
                  Colors.GREEN if passed == total else Colors.YELLOW)
    print("=" * 60 + "\n")

    return passed == total


def interactive_menu():
    """Interactive test menu"""
    while True:
        print_colored("\n" + "=" * 60, Colors.BOLD)
        print_colored("AGENT TESTING MENU", Colors.BOLD)
        print_colored("=" * 60, Colors.END)
        print("\n1. Health Check")
        print("2. Basic Conversation Flow")
        print("3. Semantic Memory Test")
        print("4. Conversation Management")
        print("5. Statistics & Analytics")
        print("6. Day 2 Scenario (Memory Persistence)")
        print("7. Error Handling Tests")
        print("8. Run All Tests")
        print("9. Exit")

        choice = input("\nEnter choice (1-9): ").strip()

        if choice == "1":
            check_api_health()
        elif choice == "2":
            test_basic_flow()
        elif choice == "3":
            # Need conversation ID
            response = requests.get(f"{BASE_URL}/conversations/test_user_123")
            data = response.json()
            if data['count'] > 0:
                test_semantic_memory(data['conversations'][0]['conversation_id'])
            else:
                print_colored("No conversations found. Run basic test first.", Colors.YELLOW)
        elif choice == "4":
            test_conversation_management()
        elif choice == "5":
            test_conversation_stats()
        elif choice == "6":
            test_day2_scenario()
        elif choice == "7":
            test_error_handling()
        elif choice == "8":
            run_all_tests()
        elif choice == "9":
            print_colored("\nGoodbye! 👋", Colors.CYAN)
            break
        else:
            print_colored("Invalid choice. Please try again.", Colors.RED)

        input("\nPress Enter to continue...")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        # Command line argument provided
        if sys.argv[1] == "--all":
            run_all_tests()
        elif sys.argv[1] == "--health":
            check_api_health()
        else:
            print("Usage: python test_agent.py [--all|--health]")
    else:
        # Interactive menu
        interactive_menu()