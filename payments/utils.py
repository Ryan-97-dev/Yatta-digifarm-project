import re
import requests
import base64
from datetime import datetime
from django.conf import settings
from requests.auth import HTTPBasicAuth
import logging

logger = logging.getLogger(__name__)

def normalize_mpesa_phone_number(phone_number):
    """Normalize Kenyan M-Pesa phone numbers to 2547XXXXXXXX format."""
    if not phone_number:
        return None

    phone_number = str(phone_number).strip()
    digits = re.sub(r'\D+', '', phone_number)

    # Normalize common international prefixes
    if digits.startswith('00') and len(digits) == 14 and digits[2:5] == '254':
        digits = digits[2:]

    # Accept 13 digits: 2540712345678
    if len(digits) == 13 and digits.startswith('2540'):
        return '254' + digits[4:]

    # Accept 12 digits: 254712345678
    if len(digits) == 12 and digits.startswith('254'):
        return digits

    # Accept 10 digits: 0712345678
    if len(digits) == 10 and digits.startswith('0'):
        return '254' + digits[1:]

    # Accept 9 digits: 712345678
    if len(digits) == 9 and digits.startswith('7'):
        return '254' + digits

    logger.warning(f"Unable to normalize phone number '{phone_number}' -> '{digits}'")
    return None


def get_mpesa_access_token():
    """Get M-Pesa access token"""
    consumer_key = settings.MPESA_CONSUMER_KEY
    consumer_secret = settings.MPESA_CONSUMER_SECRET

    api_url = "https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
    if settings.MPESA_ENVIRONMENT == 'production':
        api_url = "https://api.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"

    try:
        r = requests.get(api_url, auth=HTTPBasicAuth(consumer_key, consumer_secret), timeout=30)
        r.raise_for_status()  # Raise exception for bad status codes

        response_data = r.json()
        mpesa_access_token = response_data.get('access_token')

        if not mpesa_access_token:
            logger.error(f"Failed to get access token. Response: {response_data}")
            return None

        logger.info("Successfully obtained M-Pesa access token")
        return mpesa_access_token

    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP Error getting M-Pesa token: {e.response.status_code} - {e.response.text}")
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"Error getting M-Pesa token: {e}")
        return None
    except ValueError as e:
        logger.error(f"Error parsing M-Pesa token response: {e}")
        return None

def initiate_stk_push(phone_number, amount, reference, description):
    """Initiate M-Pesa STK push"""
    access_token = get_mpesa_access_token()
    if not access_token:
        return {"error": "Failed to get access token"}

    api_url = "https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
    if settings.MPESA_ENVIRONMENT == 'production':
        api_url = "https://api.safaricom.co.ke/mpesa/stkpush/v1/processrequest"

    headers = {"Authorization": f"Bearer {access_token}"}

    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    password_str = settings.MPESA_SHORTCODE + settings.MPESA_PASSKEY + timestamp
    password = base64.b64encode(password_str.encode('utf-8')).decode('utf-8')

    phone_number = normalize_mpesa_phone_number(phone_number)
    if not phone_number:
        return {"error": "Invalid phone number format. Use 07XXXXXXXX, 712345678, 2547XXXXXXXX, +2547XXXXXXXX, or 002547XXXXXXXX."}

    payload = {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "TransactionType": "CustomerPayBillOnline",
        "Amount": int(float(amount)),
        "PartyA": phone_number,
        "PartyB": settings.MPESA_SHORTCODE,
        "PhoneNumber": phone_number,
        "CallBackURL": settings.MPESA_CALLBACK_URL,
        "AccountReference": reference[:12],  # limit to 12 chars
        "TransactionDesc": description[:13]  # limit to 13 chars
    }

    try:
        logger.info(f"Initiating STK push for phone {phone_number}, amount {amount}")
        logger.debug(f"STK push payload: {payload}")
        logger.debug(f"STK push headers: Authorization: Bearer {access_token[:20]}...")
        
        response = requests.post(api_url, json=payload, headers=headers, timeout=30)
        
        logger.debug(f"STK push response status: {response.status_code}")
        logger.debug(f"STK push response body: {response.text}")
        
        response.raise_for_status()

        response_data = response.json()
        logger.info(f"STK push response: {response_data}")

        return response_data

    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP {e.response.status_code}: {e.response.text}"
        logger.error(f"HTTP Error initiating STK push: {error_msg}")
        return {"error": error_msg}
    except requests.exceptions.RequestException as e:
        logger.error(f"Error initiating STK push: {e}")
        return {"error": str(e)}
    except ValueError as e:
        logger.error(f"Error parsing STK push response: {e}")
        return {"error": str(e)}


def _stk_password_payload():
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    password_str = settings.MPESA_SHORTCODE + settings.MPESA_PASSKEY + timestamp
    password = base64.b64encode(password_str.encode('utf-8')).decode('utf-8')
    return timestamp, password


def query_stk_push_status(checkout_request_id):
    """Query Daraja for the result of an STK push (fallback when callback is unreachable)."""
    access_token = get_mpesa_access_token()
    if not access_token:
        return {"error": "Failed to get access token"}

    api_url = "https://sandbox.safaricom.co.ke/mpesa/stkpushquery/v1/query"
    if settings.MPESA_ENVIRONMENT == 'production':
        api_url = "https://api.safaricom.co.ke/mpesa/stkpushquery/v1/query"

    timestamp, password = _stk_password_payload()
    payload = {
        "BusinessShortCode": settings.MPESA_SHORTCODE,
        "Password": password,
        "Timestamp": timestamp,
        "CheckoutRequestID": checkout_request_id,
    }
    headers = {"Authorization": f"Bearer {access_token}"}

    try:
        response = requests.post(api_url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        logger.info(f"STK query response for {checkout_request_id}: {data}")
        return data
    except requests.exceptions.HTTPError as e:
        error_msg = f"HTTP {e.response.status_code}: {e.response.text}"
        logger.error(f"HTTP Error querying STK push: {error_msg}")
        return {"error": error_msg}
    except requests.exceptions.RequestException as e:
        logger.error(f"Error querying STK push: {e}")
        return {"error": str(e)}
    except ValueError as e:
        logger.error(f"Error parsing STK query response: {e}")
        return {"error": str(e)}
