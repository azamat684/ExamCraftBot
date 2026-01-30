import base64

def encode_id(user_id: int) -> str:
    # Convert ID to string, encode to bytes, then to base64
    user_id_str = str(user_id)
    encoded_bytes = base64.urlsafe_b64encode(user_id_str.encode())
    return encoded_bytes.decode().rstrip("=")  # Remove padding for cleaner URLs

def decode_id(encoded_str: str) -> int:
    try:
        # Add padding back and decode
        padding = "=" * (4 - len(encoded_str) % 4)
        decoded_bytes = base64.urlsafe_b64decode(encoded_str + padding)
        return int(decoded_bytes.decode())
    except Exception:
        return None