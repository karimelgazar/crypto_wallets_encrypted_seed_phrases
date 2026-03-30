# Crypto Wallets

AES-256-GCM encryption/decryption tool for seed phrase word files. Encrypts your seed phrase into a compact Base64 blob (keyed via Argon2id) and decrypts it back, all secured with a numeric key you provide interactively.

## Project Structure

```
crypto_wallets/
├── seed_cipher.py            # Encrypt / decrypt seed phrases
├── generate_wallet_pdfs.py   # Generate QR codes & PDFs for all wallets
├── A4_template.html           # HTML template for wallet PDFs
├── pyproject.toml             # Project config & dependencies
├── uv.lock                   # Dependency lockfile
├── .python-version           # Python 3.12
├── wallets/
│   ├── hashpack/             # HashPack wallet assets
│   ├── ledger/               # Ledger wallet assets
│   └── trustwallet/          # Trust Wallet assets
└── pdfs/                     # Generated PDFs per wallet
```

## How to Install uv

[uv](https://docs.astral.sh/uv/getting-started/installation/) is a fast Python package manager.

**macOS / Linux:**

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Windows:**

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Via pip:**

```sh
pip install uv
```

## How to Start

> [!CAUTION]
> **Only `.txt` files** are accepted for both input and output. If `-o` is omitted, the output is saved next to the input file as `{stem}_{encrypted|decrypted}.txt`.

> [!IMPORTANT]  
> CRUCIAL INFORMATION: For the input decrypted seed phrases file, the should be **ONE WORD PER LINE**.

1. Install dependencies (handled automatically by uv on first run):

```sh
uv sync
```

2. Prepare your seed phrase in a `.txt` file (**one word per line**).

3. Encrypt:

```sh
uv run seed_cipher.py -e -i seed.txt -o my_seed_encrypted.txt
# or omit -o to auto-generate: seed_encrypted.txt
uv run seed_cipher.py -e -i seed.txt
```

4. Decrypt:

```sh
uv run seed_cipher.py -d -i ledger/ledger_encrypted.txt -o ledger/ledger_decrypted.txt
# or omit -o to auto-generate: ledger/ledger_encrypted_decrypted.txt
uv run seed_cipher.py -d -i ledger/ledger_encrypted.txt
```

5. (Optional) Generate QR codes and PDFs for all wallets:

```sh
uv run generate_wallet_pdfs.py
```

This walks `wallets/`, generates a high-res QR code for each encrypted seed, fills the `A4_template.html`, and converts it to PDF via Chrome headless. Output goes to `pdfs/{wallet_name}/`.

## Crypto Coins

I am interested in these coins:

- ADA
- ALGO
- BTC
- DOGE
- DOT
- HBAR
- OM
- RAY
- SOL
- SUI
- XLM
- XRP