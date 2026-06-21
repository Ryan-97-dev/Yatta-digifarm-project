#!/usr/bin/env python
"""
M-Pesa Access Token Debugging Script
Use this to test if you can get an access token from Safaricom Daraja API
"""

import os
import sys
import django
import requests
from requests.auth import HTTPBasicAuth

# Setup Django
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'yatta_digifarm.settings')
django.setup()

from django.conf import settings

def test_token_generation():
    """Test M-Pesa token generation"""
    print("=" * 60)
    print("M-Pesa Access Token Debug Test")
    print("=" * 60)
    
    consumer_key = settings.MPESA_CONSUMER_KEY.strip()
    consumer_secret = settings.MPESA_CONSUMER_SECRET.strip()
    environment = settings.MPESA_ENVIRONMENT
    
    print(f"\nConfiguration:")
    print(f"  Environment: {environment}")
    print(f"  Consumer Key: {consumer_key[:15]}...")
    print(f"  Consumer Key Length: {len(consumer_key)}")
    print(f"  Consumer Secret Length: {len(consumer_secret)}")
    
    # Determine the correct URL
    if environment == 'sandbox':
        token_url = "https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
    else:
        token_url = "https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
    
    print(f"\nToken URL: {token_url}")
    
    # Test the token request
    print("\nAttempting to get access token...")
    try:
        response = requests.get(
            token_url,
            auth=HTTPBasicAuth(consumer_key, consumer_secret),
            timeout=30
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Headers: {dict(response.headers)}")
        print(f"Response Body: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            access_token = data.get('access_token')
            if access_token:
                print(f"\n✓ SUCCESS! Access Token: {access_token[:20]}...")
                print(f"  Expires in: {data.get('expires_in')} seconds")
                return True
            else:
                print(f"\n✗ No access token in response")
                print(f"  Response: {data}")
                return False
        else:
            print(f"\n✗ Failed with status {response.status_code}")
            print("  Possible causes:")
            print("  - Invalid Consumer Key/Secret")
            print("  - Credentials have expired")
            print("  - Your Daraja account doesn't have API access")
            return False
            
    except requests.exceptions.Timeout:
        print("\n✗ Request timed out")
        print("  Check your internet connection")
        return False
    except requests.exceptions.ConnectionError:
        print("\n✗ Connection error")
        print("  Check if Safaricom API is accessible")
        return False
    except Exception as e:
        print(f"\n✗ Unexpected error: {e}")
        return False

if __name__ == '__main__':
    success = test_token_generation()
    sys.exit(0 if success else 1)