import asyncio
import time
import requests
from typing import List
import statistics

BASE_URL = "http://localhost:8000"


def test_response_time():
    """Test response time for a single message."""
    print("=" * 60)
    print("PERFORMANCE TEST: Single Message Response Time")
    print("=" * 60)
    
    # Create conversation
    print("\n1. Creating conversation...")
    response = requests.post(
        f"{BASE_URL}/conversations",
        json={"user_id": "perf_test_user", "title": "Performance Test"}
    )
    conv_id = response.json()["conversation_id"]
    print(f"✓ Created: {conv_id}")
    
    # Test messages
    test_messages = [
        "Hello, how are you?",
        "Tell me about Python programming.",
        "What's the weather like?",
        "Explain machine learning in simple terms.",
        "What's 2+2?"
    ]
    
    times = []
    
    print("\n2. Sending test messages...")
    for i, msg in enumerate(test_messages, 1):
        print(f"\n   Message {i}: {msg}")
        
        start = time.time()
        response = requests.post(
            f"{BASE_URL}/message",
            json={"conversation_id": conv_id, "message": msg}
        )
        elapsed = time.time() - start
        
        if response.status_code == 200:
            result = response.json()
            times.append(elapsed)
            print(f"   ✓ Response time: {elapsed:.2f}s")
            print(f"     Tokens: {result['context_tokens']}, "
                  f"Relevant: {result['relevant_count']}, "
                  f"Recent: {result['recent_count']}")
        else:
            print(f"   ✗ Error: {response.status_code}")
    
    # Statistics
    print("\n" + "=" * 60)
    print("RESULTS:")
    print("=" * 60)
    print(f"  Messages sent: {len(times)}")
    print(f"  Average time: {statistics.mean(times):.2f}s")
    print(f"  Median time: {statistics.median(times):.2f}s")
    print(f"  Min time: {min(times):.2f}s")
    print(f"  Max time: {max(times):.2f}s")
    print(f"  Total time: {sum(times):.2f}s")
    print("=" * 60)
    
    # Performance rating
    avg_time = statistics.mean(times)
    if avg_time < 1.0:
        rating = "🚀 EXCELLENT"
    elif avg_time < 2.0:
        rating = "✅ GOOD"
    elif avg_time < 4.0:
        rating = "⚠️  ACCEPTABLE"
    else:
        rating = "❌ SLOW"
    
    print(f"\nPerformance Rating: {rating}")
    return times


async def test_concurrent_requests():
    """Test handling of concurrent requests."""
    print("\n" + "=" * 60)
    print("PERFORMANCE TEST: Concurrent Requests")
    print("=" * 60)
    
    # Create multiple conversations
    print("\n1. Creating conversations...")
    conv_ids = []
    for i in range(3):
        response = requests.post(
            f"{BASE_URL}/conversations",
            json={"user_id": f"concurrent_user_{i}", "title": f"Concurrent Test {i}"}
        )
        conv_ids.append(response.json()["conversation_id"])
    print(f"✓ Created {len(conv_ids)} conversations")
    
    # Send concurrent messages
    print("\n2. Sending concurrent messages...")
    
    async def send_message(conv_id: str, message: str, index: int):
        start = time.time()
        response = await asyncio.to_thread(
            requests.post,
            f"{BASE_URL}/message",
            json={"conversation_id": conv_id, "message": message}
        )
        elapsed = time.time() - start
        return index, elapsed, response.status_code
    
    # Create tasks
    tasks = []
    for i, conv_id in enumerate(conv_ids):
        tasks.append(send_message(conv_id, f"Test message {i}", i))
    
    # Run concurrently
    start_time = time.time()
    results = await asyncio.gather(*tasks)
    total_time = time.time() - start_time
    
    # Display results
    print("\n   Results:")
    for idx, elapsed, status in results:
        status_icon = "✓" if status == 200 else "✗"
        print(f"   {status_icon} Request {idx}: {elapsed:.2f}s (Status: {status})")
    
    print(f"\n   Total time (concurrent): {total_time:.2f}s")
    print(f"   Average time per request: {statistics.mean([r[1] for r in results]):.2f}s")
    
    # Compare with sequential
    print("\n3. Comparing with sequential execution...")
    seq_start = time.time()
    for i, conv_id in enumerate(conv_ids):
        requests.post(
            f"{BASE_URL}/message",
            json={"conversation_id": conv_id, "message": f"Sequential test {i}"}
        )
    seq_time = time.time() - seq_start
    
    print(f"   Sequential time: {seq_time:.2f}s")
    speedup = seq_time / total_time
    print(f"   Speedup: {speedup:.2f}x")
    
    return results


def test_api_health():
    """Quick health check."""
    print("\n" + "=" * 60)
    print("API Health Check")
    print("=" * 60)
    
    try:
        start = time.time()
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        elapsed = time.time() - start
        
        if response.status_code == 200:
            data = response.json()
            print(f"✓ API Status: {data['status']}")
            print(f"  Database: {data['database']}")
            print(f"  Agent Service: {data['agent_service']}")
            print(f"  Response time: {elapsed:.3f}s")
            return True
        else:
            print(f"✗ API unhealthy: {response.status_code}")
            return False
    except Exception as e:
        print(f"✗ Cannot reach API: {e}")
        return False


def test_memory_retrieval():
    """Test semantic memory retrieval performance."""
    print("\n" + "=" * 60)
    print("PERFORMANCE TEST: Memory Retrieval")
    print("=" * 60)
    
    # Create conversation
    response = requests.post(
        f"{BASE_URL}/conversations",
        json={"user_id": "memory_test_user", "title": "Memory Test"}
    )
    conv_id = response.json()["conversation_id"]
    
    # Add multiple messages on different topics
    print("\n1. Adding messages on various topics...")
    topics = [
        "Let's talk about Python programming",
        "Now let's discuss machine learning",
        "What about web development with FastAPI?",
        "Tell me about databases and SQL",
        "How does async/await work in Python?",
        "Explain REST APIs",
        "What is Docker?",
        "How do embeddings work?",
    ]
    
    for msg in topics:
        requests.post(
            f"{BASE_URL}/message",
            json={"conversation_id": conv_id, "message": msg}
        )
    
    print(f"✓ Added {len(topics)} messages")
    
    # Test memory retrieval
    print("\n2. Testing semantic search...")
    search_queries = [
        "Tell me about Python",  # Should find Python-related messages
        "What did we discuss about APIs?",  # Should find API messages
        "Remind me about databases",  # Should find database message
    ]
    
    for query in search_queries:
        print(f"\n   Query: {query}")
        start = time.time()
        response = requests.post(
            f"{BASE_URL}/message",
            json={"conversation_id": conv_id, "message": query}
        )
        elapsed = time.time() - start
        
        if response.status_code == 200:
            result = response.json()
            print(f"   ✓ Retrieved in {elapsed:.2f}s")
            print(f"     Relevant messages: {result['relevant_count']}")
            print(f"     Context tokens: {result['context_tokens']}")
        else:
            print(f"   ✗ Error: {response.status_code}")


def run_all_tests():
    """Run complete performance test suite."""
    print("\n" + "=" * 60)
    print("PERFORMANCE TEST SUITE")
    print("=" * 60)
    
    # Check if API is running
    if not test_api_health():
        print("\n❌ API not running. Start it with: python main.py")
        return
    
    print("\n\n")
    
    # Run tests
    test_response_time()
    
    print("\n\n")
    asyncio.run(test_concurrent_requests())
    
    print("\n\n")
    test_memory_retrieval()
    
    print("\n\n" + "=" * 60)
    print("✓ ALL PERFORMANCE TESTS COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    print("Performance Testing Suite")
    print("=" * 60)
    print("1. Single Message Response Time")
    print("2. Concurrent Requests")
    print("3. Memory Retrieval Performance")
    print("4. Health Check Only")
    print("5. Run All Tests")
    
    choice = input("\nEnter choice (1-5): ").strip()
    
    if choice == "1":
        test_response_time()
    elif choice == "2":
        asyncio.run(test_concurrent_requests())
    elif choice == "3":
        test_memory_retrieval()
    elif choice == "4":
        test_api_health()
    elif choice == "5":
        run_all_tests()
    else:
        print("Invalid choice")