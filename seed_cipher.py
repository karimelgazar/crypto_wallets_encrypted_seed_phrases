"""
seed_cipher.py -- AES-256-GCM encryption/decryption for seed phrase word files.

Usage:
  uv run seed_cipher.py -e -i seed.txt -o seed_encrypted.txt
  uv run seed_cipher.py -d -i seed_encrypted.txt -o seed_decrypted.txt
  uv run seed_cipher.py -e -i seed.txt            # output -> seed_encrypted.txt
  uv run seed_cipher.py -d -i seed_encrypted.txt   # output -> seed_decrypted.txt

Only .txt files are accepted for both input and output.
If -o is omitted, output is saved next to the input as {stem}_{encrypted|decrypted}.txt.
The key is a numeric string you provide interactively; it is fed through Argon2id to
derive a 32-byte AES-256 key. Each encrypted blob includes a random 16-byte salt so
the same key produces different ciphertext every time.
Input file: one word per line.
Encrypted output: Base64(salt[16] + nonce[12] + ciphertext + tag[16]).
Decrypted output: numbered uppercase words, e.g. "07. GREEN".
"""

import argparse
import base64
import os
import sys
from pathlib import Path

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
except ImportError:
    print("[ERROR] Missing dependency. Run:  pip install cryptography")
    sys.exit(1)

try:
    from argon2.low_level import Type, hash_secret_raw
except ImportError:
    print("[ERROR] Missing dependency. Run:  pip install argon2-cffi")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Key derivation
# ---------------------------------------------------------------------------


def validate_key(big_int_str: str) -> None:
    """
    Validate that the string is a positive integer.

    Parameters
    ----------
    big_int_str : str
        The raw key string entered by the user.

    Raises
    ------
    ValueError
        If the string contains non-digit characters.
    """
    stripped = big_int_str.strip()
    if not stripped.isdigit():
        raise ValueError("Key must be a positive integer (digits only, no spaces or symbols).")


def derive_key(big_int_str: str, salt: bytes) -> bytes:
    """
    Derive a 32-byte AES-256 key from an integer string using Argon2id.

    Parameters
    ----------
    big_int_str : str
        The numeric key string to derive from.
    salt : bytes
        Random salt bytes for the KDF.

    Returns
    -------
    bytes
        32-byte key suitable for AES-256-GCM.
    """
    validate_key(big_int_str)
    return hash_secret_raw(
        secret=big_int_str.strip().encode("utf-8"),
        salt=salt,
        time_cost=4,
        memory_cost=262144,  # 256MB
        parallelism=4,
        hash_len=32,
        type=Type.ID,
    )


# ---------------------------------------------------------------------------
# Whole-file encrypt / decrypt  (single blob)
# ---------------------------------------------------------------------------

SEPARATOR = "\n"  # internal delimiter between words inside the plaintext blob


SALT_SIZE = 16


def encrypt_file(words: list[str], key_str: str) -> str:
    """
    Encrypt a list of words into a single AES-256-GCM blob.

    Joins all words with newlines, encrypts as one blob using Argon2id-derived
    key. A random 16-byte salt is prepended to the output.

    Parameters
    ----------
    words : list[str]
        The seed phrase words to encrypt.
    key_str : str
        The numeric key string used for key derivation.

    Returns
    -------
    str
        Base64-encoded string: Base64(salt[16] + nonce[12] + ciphertext + tag[16]).
    """
    salt = os.urandom(SALT_SIZE)
    key = derive_key(key_str, salt)
    plaintext = SEPARATOR.join(words).encode("utf-8")
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    ct = aesgcm.encrypt(nonce, plaintext, None)
    return base64.b64encode(salt + nonce + ct).decode("ascii")


def decrypt_file(b64_blob: str, key_str: str) -> list[str]:
    """
    Decrypt a Base64 blob produced by encrypt_file.

    Parameters
    ----------
    b64_blob : str
        Base64-encoded encrypted blob to decrypt.
    key_str : str
        The numeric key string used for key derivation.

    Returns
    -------
    list[str]
        List of words in original order.

    Raises
    ------
    ValueError
        On corrupted data, wrong key, or tampered content.
    """
    try:
        blob = base64.b64decode(b64_blob.strip())
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid Base64 data -- file may be corrupted.") from exc

    if len(blob) < SALT_SIZE + 12 + 16:
        raise ValueError("Blob too short -- file may be corrupted.")

    salt = blob[:SALT_SIZE]
    nonce = blob[SALT_SIZE : SALT_SIZE + 12]
    ct = blob[SALT_SIZE + 12 :]
    key = derive_key(key_str, salt)
    aesgcm = AESGCM(key)

    try:
        plaintext = aesgcm.decrypt(nonce, ct, None)
    except Exception as exc:
        raise ValueError("Decryption failed -- wrong key or the file has been tampered with.") from exc

    return plaintext.decode("utf-8").split(SEPARATOR)


# ---------------------------------------------------------------------------
# File I/O
# ---------------------------------------------------------------------------


def read_words(path: Path) -> list[str]:
    """
    Read a seed phrase file, returning the last token of each non-empty line.

    Parameters
    ----------
    path : Path
        Path to the seed phrase text file.

    Returns
    -------
    list[str]
        List of seed words extracted from each line.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    return [ln.strip().split()[-1] for ln in lines if ln.strip()]


def write_encrypted(path: Path, blob: str) -> None:
    """
    Write an encrypted blob string to a text file.

    Parameters
    ----------
    path : Path
        Destination file path.
    blob : str
        The Base64-encoded encrypted blob to write.
    """
    path.write_text(blob, encoding="utf-8")


def write_decrypted(path: Path, words: list[str]) -> None:
    """
    Write numbered uppercase words, e.g. ``01. ABANDON``.

    Parameters
    ----------
    path : Path
        Destination file path.
    words : list[str]
        The decrypted seed phrase words.
    """
    lines = [f"{i:02d}. {w.upper()}" for i, w in enumerate(words, 1)]
    path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    """
    Build and return the argument parser for the CLI.

    Returns
    -------
        Configured ArgumentParser instance.
    """
    p = argparse.ArgumentParser(
        description="AES-256-GCM cipher for seed phrase word files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--encrypt", "-e", action="store_true", help="Encrypt the input file.")
    mode.add_argument("--decrypt", "-d", action="store_true", help="Decrypt the input file.")
    p.add_argument("-i", "--input", required=True, metavar="FILE", help="Input file (.txt).")
    p.add_argument(
        "-o",
        "--output",
        required=False,
        default=None,
        metavar="FILE",
        help="Output file (.txt). Defaults to {stem}_{encrypted|decrypted}.txt",
    )
    return p


def prompt_key() -> str:
    """
    Prompt the user for a numeric encryption key until valid.

    Returns
    -------
        Validated key string.
    """
    while True:
        key_str = input("Enter your encryption key (number): ")
        try:
            validate_key(key_str)
        except ValueError as e:
            print(f"[ERROR] {e}\nTry again.\n")
            continue
        return key_str


def prompt_key_with_confirm() -> str:
    """
    Prompt the user for a numeric key twice (with confirmation) until valid.

    Returns
    -------
        Validated key string.
    """
    while True:
        key1 = input("Enter your encryption key (number): ")
        key2 = input("Confirm your encryption key: ")
        if key1 != key2:
            print("[ERROR] Keys do not match. Try again.\n")
            continue
        try:
            validate_key(key1)
        except ValueError as e:
            print(f"[ERROR] {e}\nTry again.\n")
            continue
        return key1


def main() -> None:
    """Entry point: parse args and encrypt or decrypt a seed phrase file."""
    parser = build_parser()
    args = parser.parse_args()

    input_path = Path(args.input)

    if input_path.suffix.lower() != ".txt":
        print("[ERROR] Input file must be a .txt file.")
        sys.exit(1)

    if not input_path.exists():
        print(f"[ERROR] Input file not found: {input_path}")
        sys.exit(1)

    if args.output is not None:
        output_path = Path(args.output)
        if output_path.suffix.lower() != ".txt":
            print("[ERROR] Output file must be a .txt file.")
            sys.exit(1)
    else:
        suffix = "encrypted" if args.encrypt else "decrypted"
        stem = input_path.stem.replace("_encrypted", "").replace("_decrypted", "")
        output_path = input_path.with_stem(f"{stem}_{suffix}")

    if args.encrypt:
        print("You will be asked to enter your key TWICE to confirm.")
        key = prompt_key_with_confirm()
    else:
        key = prompt_key()

    if args.encrypt:
        words = read_words(input_path)
        if not words:
            print("[ERROR] Input file is empty.")
            sys.exit(1)
        print(f"\nEncrypting {len(words)} word(s) as a single blob...")
        blob = encrypt_file(words, key)
        write_encrypted(output_path, blob)
        print(f"[OK] Encrypted -> {output_path}  ({len(blob)} chars)")

    else:
        raw = input_path.read_text(encoding="utf-8").strip()
        if not raw:
            print("[ERROR] Input file is empty.")
            sys.exit(1)
        print("\nDecrypting...")
        try:
            words = decrypt_file(raw, key)
        except ValueError as e:
            print(f"[ERROR] {e}")
            sys.exit(1)
        write_decrypted(output_path, words)
        print(f"[OK] Decrypted {len(words)} word(s) -> {output_path}")


if __name__ == "__main__":
    main()
