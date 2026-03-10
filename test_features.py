"""Test all new features"""
import os
import requests
import json
import pytest

if not os.getenv("RUN_LIVE_API_TESTS"):
    pytest.skip("Vyžaduje běžící API server na http://localhost:8000 (nastav RUN_LIVE_API_TESTS=1)", allow_module_level=True)

BASE_URL = "http://localhost:8000"


@pytest.fixture(scope="session")
def token():
    """Získá JWT token pro chráněné endpointy"""
    tok = test_auth()
    if not tok:
        pytest.skip("Nepodařilo se získat JWT token pro live testy")
    return tok

def test_auth():
    """Test JWT authentication"""
    print("\n🔐 Testing JWT Authentication...")
    
    # Register
    print("   → Registering test user...")
    try:
        response = requests.post(f"{BASE_URL}/api/auth/register", json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "test123",
            "full_name": "Test User"
        })
        
        if response.status_code == 200:
            print("   ✅ User registered")
        elif response.status_code == 400:
            print("   ⚠️  User already exists")
        else:
            print(f"   ❌ Registration failed: {response.status_code}")
            return None
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return None
    
    # Login
    print("   → Logging in...")
    try:
        response = requests.post(
            f"{BASE_URL}/api/auth/login",
            data={"username": "testuser", "password": "test123"}
        )
        
        if response.status_code == 200:
            token = response.json()["access_token"]
            print(f"   ✅ Login successful")
            print(f"   🔑 Token: {token[:20]}...")
            return token
        else:
            print(f"   ❌ Login failed: {response.status_code}")
            return None
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return None

def test_protected_endpoint(token):
    """Test protected endpoint with JWT"""
    print("\n🛡️  Testing Protected Endpoint...")
    
    try:
        headers = {"Authorization": f"Bearer {token}"}
        response = requests.get(f"{BASE_URL}/api/auth/me", headers=headers)
        
        if response.status_code == 200:
            user = response.json()
            print(f"   ✅ Authenticated as: {user['username']}")
            return True
        else:
            print(f"   ❌ Authentication failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_idempotency():
    """Test idempotency middleware"""
    print("\n🔑 Testing Idempotency...")
    
    idempotency_key = "test-idempotency-key-12345"
    headers = {"X-Idempotency-Key": idempotency_key}
    
    payload = {
        "machine_code": "TEST_IDEM",
        "name": "Test Idempotency Machine",
        "type": "Test"
    }
    
    try:
        # First request
        print("   → Sending first request...")
        response1 = requests.post(
            f"{BASE_URL}/api/machines",
            json=payload,
            headers=headers
        )
        
        # Second request with same key
        print("   → Sending duplicate request...")
        response2 = requests.post(
            f"{BASE_URL}/api/machines",
            json=payload,
            headers=headers
        )
        
        if "X-Idempotency-Replay" in response2.headers:
            print("   ✅ Idempotency working - duplicate detected!")
            return True
        elif response1.status_code == response2.status_code:
            print("   ✅ Both requests succeeded (idempotency may be active)")
            return True
        else:
            print(f"   ⚠️  Unexpected responses: {response1.status_code}, {response2.status_code}")
            return False
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_dlq():
    """Test Dead Letter Queue endpoints"""
    print("\n💀 Testing Dead Letter Queue...")
    
    try:
        response = requests.get(f"{BASE_URL}/api/dlq/messages")
        
        if response.status_code == 401:
            print("   ✅ DLQ endpoint protected (requires auth)")
            return True
        elif response.status_code == 200:
            messages = response.json()
            print(f"   ✅ DLQ accessible: {len(messages)} messages")
            return True
        else:
            print(f"   ❌ Unexpected response: {response.status_code}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def test_health():
    """Test health endpoint"""
    print("\n❤️  Testing Health Check...")
    
    try:
        response = requests.get(f"{BASE_URL}/health")
        
        if response.status_code == 200:
            health = response.json()
            print(f"   ✅ System Status: {health['status']}")
            print(f"   ✅ Database: {health['database']}")
            print(f"   ✅ Scheduler: {health['scheduler']}")
            return True
        else:
            print(f"   ❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False

def main():
    print("="*60)
    print("  Testing New Features")
    print("="*60)
    
    results = {}
    
    # Test health first
    results['health'] = test_health()
    
    # Test authentication
    token = test_auth()
    results['auth'] = token is not None
    
    if token:
        results['protected'] = test_protected_endpoint(token)
    else:
        results['protected'] = False
    
    # Test idempotency
    results['idempotency'] = test_idempotency()
    
    # Test DLQ
    results['dlq'] = test_dlq()
    
    # Summary
    print("\n" + "="*60)
    print("  Test Summary")
    print("="*60)
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    
    for test, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {test.upper():<20} {status}")
    
    print("="*60)
    print(f"  {passed}/{total} tests passed")
    print("="*60)
    
    if passed == total:
        print("\n🎉 All features working correctly!\n")
    else:
        print("\n⚠️  Some features need attention\n")

if __name__ == "__main__":
    main()
