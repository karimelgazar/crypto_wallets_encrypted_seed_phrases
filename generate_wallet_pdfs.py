"""
generate_wallet_pdfs.py -- Generate QR codes and PDFs for all wallets.

Walks wallets/, generates high-res QR codes from encrypted seeds,
fills the A4 HTML template, and converts to PDF via Chrome headless.

Usage:
  uv run generate_wallet_pdfs.py
"""

import subprocess  # noqa: S404
import sys
from pathlib import Path

try:
    import qrcode
except ImportError:
    print("[ERROR] Missing dependency. Run:  pip install qrcode[pil]")
    sys.exit(1)

WALLETS_DIR = Path(__file__).parent / "wallets"
PDFS_DIR = Path(__file__).parent / "pdfs"
TEMPLATE_PATH = Path(__file__).parent / "A4_template.html"
QR_PX = 2048


def find_encrypted_seed(wallet_dir: Path) -> Path | None:
    """
    Return the first ``*_seed_encrypted.txt`` found in *wallet_dir*.

    Parameters
    ----------
    wallet_dir : Path
        Directory to search for the encrypted seed file.

    Returns
    -------
    Path or None
        Path to the encrypted seed file, or None if not found.
    """
    matches = list(wallet_dir.glob("*_seed_encrypted.txt"))
    return matches[0] if matches else None


def generate_qr(wallet_name: str, encrypted_seed: str, output_path: Path) -> None:
    """
    Generate a high-res QR code PNG from the encrypted seed and save it.

    Parameters
    ----------
    wallet_name : str
        Name of the wallet (used in the QR header).
    encrypted_seed : str
        The Base64-encoded encrypted seed text.
    output_path : Path
        Where to save the generated QR code PNG.
    """
    header = f"# {wallet_name.title()} Encrypted Seed"
    qr_content = f"{header}\n{'-' * len(header)}\n{encrypted_seed}"
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=20,
        border=1,
    )
    qr.add_data(qr_content)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img = img.resize((QR_PX, QR_PX))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(output_path))


def fill_template(template: str, wallet_name: str, qr_abs_path: Path, encrypted_seed: str) -> str:
    """
    Replace placeholders in the HTML template with wallet-specific values.

    Parameters
    ----------
    template : str
        Raw HTML template content with ``{{placeholder}}`` tokens.
    wallet_name : str
        Name of the wallet (e.g. ``ledger``).
    qr_abs_path : Path
        Absolute path to the QR code image file.
    encrypted_seed : str
        The Base64-encoded encrypted seed text.

    Returns
    -------
    str
        Filled HTML string ready to write to disk.
    """
    html = template.replace("{{wallet_name}}", wallet_name.upper())
    html = html.replace("{{qr_code_file_path}}", f"file://{qr_abs_path.resolve()!s}")
    icon_path = str((qr_abs_path.parent / f"{wallet_name.lower()}.svg").resolve())
    html = html.replace("{{wallet_svg_icon}}", f"file://{icon_path}")
    html = html.replace("{{encrypted_seed}}", encrypted_seed)
    return html


def html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    """
    Convert an HTML file to PDF using Chrome headless.

    Parameters
    ----------
    html_path : Path
        Path to the source HTML file.
    pdf_path : Path
        Destination path for the generated PDF.
    """
    cmd = [
        "google-chrome",
        "--headless",
        "--disable-gpu",
        f"--print-to-pdf={pdf_path}",
        "--no-pdf-header-footer",
        "--print-to-pdf-no-header",
        str(html_path),
    ]
    subprocess.run(cmd, check=True)  # noqa: S603


def main() -> None:
    """Walk wallets/ and generate QR codes, HTML, and PDFs for each wallet."""
    if not TEMPLATE_PATH.exists():
        print(f"[ERROR] Template not found: {TEMPLATE_PATH}")
        sys.exit(1)

    template = TEMPLATE_PATH.read_text(encoding="utf-8")

    for wallet_dir in sorted(WALLETS_DIR.iterdir()):
        if not wallet_dir.is_dir():
            continue

        wallet_name = wallet_dir.name
        seed_file = find_encrypted_seed(wallet_dir)

        if seed_file is None:
            print(f"[SKIP] No encrypted seed in {wallet_name}/")
            continue

        encrypted_seed = seed_file.read_text(encoding="utf-8").strip()
        print(f"\n[{wallet_name}] Loaded encrypted seed ({len(encrypted_seed)} chars)")

        qr_path = wallet_dir / "images" / f"{wallet_name}_qr_encrypted_seed.png"
        generate_qr(wallet_name, encrypted_seed, qr_path)
        print(f"[{wallet_name}] QR -> {qr_path}")

        html_content = fill_template(template, wallet_name, qr_path, encrypted_seed)

        pdf_wallet_dir = PDFS_DIR / wallet_name
        pdf_wallet_dir.mkdir(parents=True, exist_ok=True)

        html_path = pdf_wallet_dir / f"{wallet_name}.html"
        html_path.write_text(html_content, encoding="utf-8")
        print(f"[{wallet_name}] HTML -> {html_path}")

        pdf_path = pdf_wallet_dir / f"{wallet_name}.pdf"
        print(f"[{wallet_name}] Converting to PDF...")
        html_to_pdf(html_path, pdf_path)
        print(f"[{wallet_name}] PDF -> {pdf_path}")

    print("\n[DONE] All wallets processed.")


if __name__ == "__main__":
    main()
