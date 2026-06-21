# M-Pesa STK Push Setup Guide

## Prerequisites
1. **Ngrok Account**: Sign up at https://ngrok.com
2. **M-Pesa Daraja API Credentials**: Get from Safaricom Developer Portal
3. **Test Phone Number**: A Safaricom number for testing

## Setup Steps

### 1. Install ngrok
```bash
# Download from https://ngrok.com/download
# Or using Chocolatey (Windows):
choco install ngrok
```

### 2. Configure ngrok
```bash
# Authenticate ngrok (replace with your auth token)
ngrok config add-authtoken YOUR_AUTH_TOKEN
```

### 3. Start your Django server
```bash
python manage.py runserver
```

### 4. Start ngrok tunnel (in a new terminal)
```bash
ngrok http 8000
```

### 5. Update settings.py
Copy the ngrok URL (e.g., `https://abc123.ngrok.io`) and update:
```python
MPESA_CALLBACK_URL = 'https://abc123.ngrok.io/payments/mpesa/callback/'
```

### 6. Test the integration
```bash
python test_mpesa.py
```

## Troubleshooting

### Common Issues:

1. **"Failed to get access token"**
   - Check MPESA_CONSUMER_KEY and MPESA_CONSUMER_SECRET
   - Ensure you're using sandbox credentials for testing

2. **"Invalid phone number format"**
   - Phone number must be in format: 254XXXXXXXXX
   - Remove any spaces, hyphens, or brackets

3. **"STK push failed"**
   - Check MPESA_SHORTCODE and MPESA_PASSKEY
   - Verify callback URL is accessible
   - Ensure ngrok tunnel is running

4. **Callback not received**
   - Make sure ngrok tunnel is active
   - Check Django server logs for callback attempts
   - Verify MPESA_CALLBACK_URL matches your ngrok URL

### Testing Checklist:
- [ ] ngrok tunnel running on port 8000
- [ ] MPESA_CALLBACK_URL updated with ngrok URL
- [ ] Django server running
- [ ] Test script passes: `python test_mpesa.py`
- [ ] Use a real Safaricom number for testing
- [ ] Check Django logs for callback processing

### Production Deployment:
When moving to production:
1. Change MPESA_ENVIRONMENT to 'production'
2. Update credentials to production values
3. Use a proper domain instead of ngrok
4. Ensure callback URL is HTTPS
5. Test thoroughly with small amounts