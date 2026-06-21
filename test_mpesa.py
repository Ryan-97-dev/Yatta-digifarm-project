#!/usr/bin/env python
"""
M-Pesa STK Push Testing Script
Run this to test your M-Pesa configuration before deploying.
"""

import os
import sys
import django
from django.conf import settings

# Add the project directory to the Python path
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'yatta_digifarm.settings')

django.setup()

from payments.utils import get_mpesa_access_token, initiate_stk_push

def test_mpesa_connection():
    """Test M-Pesa API connection"""
    print("Testing M-Pesa API connection...")

    # Test getting access token
    print("\n1. Testing access token retrieval...")
    print(f"   Environment: {settings.MPESA_ENVIRONMENT}")
    print(f"   Consumer Key: {settings.MPESA_CONSUMER_KEY[:10]}...")
    
    token = get_mpesa_access_token()
    if token:
        print("✓ Successfully obtained access token")
        print(f"   Token: {token[:20]}...")
    else:
        print("✗ Failed to get access token")
        print("   ⚠️  This could mean:")
        print("   1. Invalid MPESA_CONSUMER_KEY or MPESA_CONSUMER_SECRET")
        print("   2. Your Daraja API credentials have expired")
        print("   3. Your Daraja account doesn't have access to the sandbox")
        print("   Please verify your credentials at https://developer.safaricom.co.ke")
        return False

    # Test STK push (with small amount for testing)
    print("\n2. Testing STK push initiation...")
    print(f"   Shortcode: {settings.MPESA_SHORTCODE}")
    print(f"   Callback URL: {settings.MPESA_CALLBACK_URL}")
    
    test_phone = "254726941137"  # Replace with your test phone number
    test_amount = 1  # Small amount for testing
    test_reference = "TEST-001"
    test_description = "Test Payment"

    response = initiate_stk_push(test_phone, test_amount, test_reference, test_description)

    if 'error' in response:
        error_msg = response['error']
        print(f"✗ STK push failed: {error_msg}")
        
        # Provide specific troubleshooting based on error
        if '404' in str(error_msg):
            print("   ⚠️  404 Error - This could mean:")
            print("   1. Your Daraja account doesn't have STK Push enabled")
            print("   2. You're using invalid credentials")
            print("   3. The API endpoint changed")
            print("   Solution: Go to https://developer.safaricom.co.ke and enable STK Push")
        elif '401' in str(error_msg) or 'Unauthorized' in str(error_msg):
            print("   ⚠️  Authentication failed - Invalid credentials")
            print("   Check MPESA_CONSUMER_KEY and MPESA_CONSUMER_SECRET")
        elif 'timeout' in str(error_msg).lower():
            print("   ⚠️  Request timed out - Network connectivity issue")
            print("   Check your internet connection")
        else:
            print(f"   ⚠️  Check your MPESA_SHORTCODE, MPESA_PASSKEY, and MPESA_CALLBACK_URL")
            print(f"   Make sure your callback URL is accessible from the internet")
        return False
    elif response.get('ResponseCode') == '0':
        print("✓ STK push initiated successfully!")
        print(f"   MerchantRequestID: {response.get('MerchantRequestID')}")
        print(f"   CheckoutRequestID: {response.get('CheckoutRequestID')}")
        print("   Check your phone for the M-Pesa prompt")
        return True
    else:
        print(f"✗ STK push failed with response: {response}")
        return False

def check_settings():
    """Check M-Pesa settings configuration"""
    print("\nChecking M-Pesa settings...")

    required_settings = [
        'MPESA_ENVIRONMENT',
        'MPESA_CONSUMER_KEY',
        'MPESA_CONSUMER_SECRET',
        'MPESA_SHORTCODE',
        'MPESA_PASSKEY',
        'MPESA_CALLBACK_URL'
    ]

    missing_settings = []
    for setting in required_settings:
        value = getattr(settings, setting, None)
        if not value:
            missing_settings.append(setting)
        elif setting == 'MPESA_CALLBACK_URL' and 'your-ngrok-url' in value:
            print(f"⚠  {setting}: {value} (This is a placeholder - update with your actual ngrok URL)")
        else:
            print(f"✓ {setting}: {'*' * len(str(value)) if 'SECRET' in setting or 'KEY' in setting else str(value)}")

    if missing_settings:
        print(f"\n✗ Missing required settings: {', '.join(missing_settings)}")
        return False

    return True

if __name__ == '__main__':
    print("M-Pesa STK Push Configuration Test")
    print("=" * 40)

    if not check_settings():
        print("\nPlease fix the settings issues above before proceeding.")
        sys.exit(1)

    print("\n" + "=" * 40)
    proceed = input("Do you want to test the M-Pesa connection? (y/N): ").lower().strip()
    if proceed == 'y':
        success = test_mpesa_connection()
        if success:
            print("\n✓ M-Pesa integration appears to be working!")
        else:
            print("\n✗ M-Pesa integration has issues. Check the errors above.")
    else:
        print("Test cancelled.")