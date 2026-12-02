
import os

import razorpay
from dotenv import load_dotenv
from fastapi import HTTPException


load_dotenv()


def get_razorpay_client():
    key_id = os.getenv("RAZORPAY_KEY_ID")
    key_secret = os.getenv("RAZORPAY_KEY_SECRET")

    if not key_id or not key_secret:
        raise HTTPException(
            status_code=500,
            detail="Razorpay credentials are not configured"
        )

    try:
        client = razorpay.Client(
            auth=(key_id, key_secret)
        )
        return client

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to initialize Razorpay client"
        )


def get_razorpay_key_id():
    key_id = os.getenv("RAZORPAY_KEY_ID")

    if not key_id:
        raise HTTPException(
            status_code=500,
            detail="Razorpay Key ID is not configured"
        )

    return key_id
