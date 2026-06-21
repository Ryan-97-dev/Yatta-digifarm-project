# M-Pesa 404 Error - Troubleshooting Guide

## The Error
```
Failed to initiate payment: 404 Client Error: Not Found for url: https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest
```

## Common Causes

### 1. **STK Push Not Enabled on Your Daraja Account** (Most Common)
This is the most likely cause of the 404 error.

**Solution:**
1. Go to https://developer.safaricom.co.ke
2. Log in to your account
3. Navigate to "My Apps" and select your application
4. Check if "Lipa na M-Pesa Online" (STK Push) is enabled
5. If not enabled, you may need to:
   - Request it from Safaricom support
   - Or use a different app that has STK Push enabled

### 2. **Invalid Credentials**
Your Consumer Key and Secret might be invalid or expired.

**Solution:**
1. Go to https://developer.safaricom.co.ke
2. Check your app credentials
3. Copy the exact Consumer Key and Secret
4. Update in `settings.py`:
```python
MPESA_CONSUMER_KEY = 'your-actual-consumer-key'
MPESA_CONSUMER_SECRET = 'your-actual-consumer-secret'
```

### 3. **Using Production Credentials with Sandbox URL (or vice versa)**
If you're using production credentials with sandbox URL or vice versa.

**Solution:**
Make sure your environment matches your credentials:
```python
# For SANDBOX
MPESA_ENVIRONMENT = 'sandbox'  # Must use sandbox credentials

# For PRODUCTION
MPESA_ENVIRONMENT = 'production'  # Must use production credentials
```

## Debugging Steps

### Step 1: Enable Django Logging
Add this to `settings.py`:
```python
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
        'file': {
            'class': 'logging.FileHandler',
            'filename': 'mpesa_debug.log',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'DEBUG',
    },
}
```

### Step 2: Run the Test Script
```bash
python test_mpesa.py
```

This will show:
- Whether the access token is being generated
- The exact error response from M-Pesa

### Step 3: Check the Logs
```bash
# Check console output for error details
# Check mpesa_debug.log for full details
```

### Step 4: Test Access Token Generation Directly
```python
python manage.py shell
```

Then in the shell:
```python
from payments.utils import get_mpesa_access_token
token = get_mpesa_access_token()
print(token)
```

If this returns `None`, the problem is with:
- Consumer Key/Secret
- Network connectivity
- Daraja account access

## M-Pesa Sandbox Test Credentials

If you don't have credentials yet, you can get them from:
1. https://developer.safaricom.co.ke
2. Create a new app
3. Request "Lipa na M-Pesa Online" (STK Push) access
4. Get your Consumer Key and Secret

### Standard Test Credentials (for reference):
```python
MPESA_ENVIRONMENT = 'sandbox'
MPESA_SHORTCODE = '174379'  # Test shortcode
MPESA_PASSKEY = 'bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919'  # Test passkey
```

### Test Phone Numbers (Sandbox)
- Safaricom: `254712345678`
- Any Safaricom number starting with 0712-0719 or 0720-0729

## Verification Checklist

- [ ] Consumer Key and Secret are valid (from https://developer.safaricom.co.ke)
- [ ] STK Push is enabled on your Daraja app
- [ ] Environment matches credentials (sandbox vs production)
- [ ] Callback URL is updated with your ngrok URL
- [ ] Network connectivity is working
- [ ] Phone number format is correct (254XXXXXXXXX)

## Still Getting 404?

If you've verified all above and still getting 404, try:

1. **Create a new Daraja app** and test with that
2. **Contact Safaricom Developer Support** at https://developer.safaricom.co.ke/support
3. **Check if your account has been rate-limited** (though 404 is unusual for this)

## Next Steps After Fixing

1. Test with `python test_mpesa.py`
2. Confirm the STK push works on your test phone
3. Test in the application UI
4. Only then consider production deployment