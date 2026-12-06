from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


class BankAccountEncryptionError(RuntimeError):
    pass


def _fernet() -> Fernet:
    key = settings.bank_account_encryption_key
    if not key:
        raise BankAccountEncryptionError(
            "BANK_ACCOUNT_ENCRYPTION_KEY is not configured; bank details cannot be stored"
        )
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as exc:
        raise BankAccountEncryptionError(
            "BANK_ACCOUNT_ENCRYPTION_KEY must be a valid Fernet key"
        ) from exc


def encrypt_account_number(account_number: str) -> str:
    return _fernet().encrypt(account_number.encode("utf-8")).decode("ascii")


def decrypt_account_number(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError, UnicodeDecodeError) as exc:
        raise BankAccountEncryptionError("Stored bank account data cannot be decrypted") from exc


def mask_account_number(last4: str) -> str:
    return f"••••••{last4}"
