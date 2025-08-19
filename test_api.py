import requests
import json
import time

def test_medical_qa():
    base_url = "http://localhost:5000"
    
    # Test 1: Check if the system is initialized
    print("Testing system status...")
    response = requests.get(f"{base_url}/api/status")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}\n")
    
    # Test 2: Initialize the system if not already initialized
    if not response.json().get("initialized", False):
        print("Initializing system (quick mode)...")
        response = requests.post(
            f"{base_url}/api/initialize",
            json={"mode": "quick"}
        )
        print(f"Initialization response: {response.status_code}")
        
        # Wait for initialization to complete
        max_attempts = 30
        for _ in range(max_attempts):
            status = requests.get(f"{base_url}/api/status").json()
            if status.get("status") == "completed":
                print("System initialized successfully!")
                break
            print(f"Waiting for initialization... ({status.get('status')})")
            time.sleep(1)
    
    # Test 3: Ask a medical question
    test_questions = [
        "What are the symptoms of diabetes?",
        "How is hypertension treated?",
        "What should I do for a migraine?"
    ]
    
    for question in test_questions:
        print(f"\nAsking: {question}")
        response = requests.post(
            f"{base_url}/api/ask",
            json={"question": question}
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"Answer: {result.get('answer', 'No answer found')}")
            print(f"Source: {result.get('source', 'Unknown')}")
        else:
            print(f"Error: {response.status_code} - {response.text}")

if __name__ == "__main__":
    test_medical_qa()
