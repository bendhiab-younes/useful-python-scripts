# ...existing code...
"""
compressImage.py
A small, configurable script to resize and compress an identity photograph to:
- roughly 26 mm x 32 mm at 300 DPI (defaults)
- output as JPG (or PNG) with a max file size (default 50 KB)
- prompts a user using a file dialog to pick an image

Requirements:
- Pillow (PIL) installed: pip install pillow
- Works on Windows; uses tkinter for the open file dialog

Configurable constants near the top:
- TARGET_SIZE_MM (width_mm, height_mm)
- DPI
- MAX_FILESIZE_KB
- DEFAULT_OUTPUT_FORMAT
"""

import io
import os
import sys
from typing import Tuple, Optional, Dict

try:
    from PIL import Image, ImageOps
except ImportError:
    print("Pillow is required. Install with: pip install pillow")
    sys.exit(1)

try:
    import tkinter as tk
    from tkinter import filedialog
except Exception:
    tk = None
    filedialog = None

# -------------------------
# User-tweakable settings
# -------------------------
TARGET_SIZE_MM: Tuple[float, float] = (26.0, 32.0)  # width, height in millimeters
DPI: int = 300
MAX_FILESIZE_KB: int = 50
MAX_FILESIZE_BYTES: int = MAX_FILESIZE_KB * 1024
DEFAULT_OUTPUT_FORMAT: str = "JPEG"  # "JPEG" or "PNG"
JPEG_QUALITY_RANGE: Tuple[int, int] = (95, 20)  # search range for JPEG quality (high -> low)
PNG_COMPRESS_LEVELS = (9,)  # try best compression first
OUTPUT_SUFFIX: str = "_compressed"
# -------------------------


def mm_to_pixels(mm_val: float, dpi: int = DPI) -> int:
    "Convert millimeters to pixels at given DPI."
    inches = mm_val / 25.4
    return max(1, int(round(inches * dpi)))


def target_pixels_from_mm(size_mm: Tuple[float, float], dpi: int = DPI) -> Tuple[int, int]:
    "Return pixel dimensions for desired mm size at DPI."
    w_mm, h_mm = size_mm
    return mm_to_pixels(w_mm, dpi), mm_to_pixels(h_mm, dpi)


def ask_for_file() -> Optional[str]:
    "Show a file-open dialog. Return the selected filepath or None."
    if filedialog is None:
        # Fallback to CLI prompt
        return input("Enter image path: ").strip() or None

    root = tk.Tk()
    root.withdraw()
    filetypes = [("Image files", "*.jpg;*.jpeg;*.png"), ("All files", "*.*")]
    filename = filedialog.askopenfilename(title="Select an identity photo (JPG/PNG)", filetypes=filetypes)
    root.destroy()
    if not filename:
        return None
    return filename


def default_output_path_from_input(input_path: str, suffix: str = OUTPUT_SUFFIX, out_format: str = DEFAULT_OUTPUT_FORMAT) -> str:
    base, _ = os.path.splitext(input_path)
    ext = ".jpg" if out_format.upper() == "JPEG" else ".png"
    return f"{base}{suffix}{ext}"


def compress_image(
    input_path: str,
    output_path: Optional[str] = None,
    size_mm: Tuple[float, float] = TARGET_SIZE_MM,
    dpi: int = DPI,
    max_bytes: int = MAX_FILESIZE_BYTES,
    out_format: str = DEFAULT_OUTPUT_FORMAT,
) -> Dict:
    """
    Resize and compress an image.
    Returns a dict with keys: success (bool), out_path, out_size_bytes, message.
    """
    out_format = out_format.upper()
    if out_format not in {"JPEG", "PNG"}:
        return {"success": False, "message": f"Unsupported output format: {out_format}"}

    try:
        img = Image.open(input_path)
    except Exception as e:
        return {"success": False, "message": f"Cannot open file: {e}"}

    # Auto-orient if EXIF orientation tag is present
    try:
        img = ImageOps.exif_transpose(img)
    except Exception:
        pass

    # Ensure RGB for JPEG (and consistent for PNG)
    if out_format == "JPEG" and img.mode != "RGB":
        img = img.convert("RGB")

    target_px = target_pixels_from_mm(size_mm, dpi)
    img_resized = img.resize(target_px, Image.LANCZOS)

    if not output_path:
        output_path = default_output_path_from_input(input_path, OUTPUT_SUFFIX, out_format)

    # Try to produce output within max_bytes
    if out_format == "JPEG":
        # Binary search for best quality that fits under max_bytes
        low_q, high_q = JPEG_QUALITY_RANGE[1], JPEG_QUALITY_RANGE[0]
        best_bytes = None
        best_q = None
        low, high = low_q, high_q
        # Ensure bounds in proper order
        low, high = min(low, high), max(low, high)

        while low <= high:
            mid = (low + high) // 2
            buf = io.BytesIO()
            try:
                img_resized.save(buf, format="JPEG", quality=mid, optimize=True, progressive=True, dpi=(dpi, dpi))
            except OSError:
                # In case optimize/progressive not compatible with Pillow version or image modes
                buf = io.BytesIO()
                img_resized.save(buf, format="JPEG", quality=mid, dpi=(dpi, dpi))
            size = buf.tell()
            if size <= max_bytes:
                best_bytes = buf.getvalue()
                best_q = mid
                # try higher quality
                low = mid + 1
            else:
                # reduce quality to decrease size
                high = mid - 1

        if best_bytes is None:
            # Nothing fit; save at the lowest possible quality and accept it
            fallback_q = min(JPEG_QUALITY_RANGE[1], 10)
            buf = io.BytesIO()
            img_resized.save(buf, format="JPEG", quality=fallback_q, optimize=True, progressive=True, dpi=(dpi, dpi))
            best_bytes = buf.getvalue()

        # write to disk
        with open(output_path, "wb") as f:
            f.write(best_bytes)
        final_size = os.path.getsize(output_path)
        success = final_size <= max_bytes
        msg = "OK" if success else "File exceeds maximum size limit"
        return {"success": success, "out_path": output_path, "out_size_bytes": final_size, "message": msg, "quality_used": best_q}

    else:  # PNG
        # Try palette reduction, then fallback to JPEG if can't meet size
        buf = io.BytesIO()
        try:
            # Convert to paletted image (8-bit) with adaptive palette
            img_pal = img_resized.convert("P", palette=Image.ADAPTIVE)
            img_pal.save(buf, format="PNG", optimize=True, dpi=(dpi, dpi))
        except Exception:
            # fallback: normal save with maximal compression
            buf = io.BytesIO()
            img_resized.save(buf, format="PNG", optimize=True, dpi=(dpi, dpi))
        if buf.tell() <= max_bytes:
            with open(output_path, "wb") as f:
                f.write(buf.getvalue())
            return {"success": True, "out_path": output_path, "out_size_bytes": buf.tell(), "message": "OK"}

        # If PNG too large, fallback to JPEG compress try
        # (Useful for photos, PNG often larger)
        return compress_image(input_path=input_path, output_path=output_path, size_mm=size_mm, dpi=dpi, max_bytes=max_bytes, out_format="JPEG")


def human_readable_bytes(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes // 1024} KB"
    return f"{num_bytes // (1024 * 1024)} MB"


def main():
    print("Compress identity photo to ~{:.1f} x {:.1f} mm at {} DPI, max {} KB".format(
        TARGET_SIZE_MM[0], TARGET_SIZE_MM[1], DPI, MAX_FILESIZE_KB
    ))
    input_path = ask_for_file()
    if not input_path:
        print("No file selected. Exiting.")
        return

    # Quick validation of input extension
    _, ext = os.path.splitext(input_path.lower())
    if ext not in (".jpg", ".jpeg", ".png"):
        print("Warning: recommended input formats are JPG or PNG (continuing anyways).")

    print(f"Processing: {input_path}")
    suggested_output = default_output_path_from_input(input_path, OUTPUT_SUFFIX, DEFAULT_OUTPUT_FORMAT)

    # Ask user for output format (simple CLI prompt; default to JPEG)
    if filedialog:
        # If GUI is available, ask using CLI prompt
        out_fmt = input(f"Choose output format (JPEG/PNG) [{DEFAULT_OUTPUT_FORMAT}]: ").strip().upper() or DEFAULT_OUTPUT_FORMAT
    else:
        out_fmt = DEFAULT_OUTPUT_FORMAT

    # Allow user to choose output path
    if filedialog:
        save_choice = input(f"Save as [{suggested_output}]? Y to accept, or enter a different filename: ").strip()
        if save_choice and save_choice.upper() != "Y":
            output_path = save_choice
        else:
            output_path = suggested_output
    else:
        output_path = suggested_output

    result = compress_image(
        input_path=input_path,
        output_path=output_path,
        size_mm=TARGET_SIZE_MM,
        dpi=DPI,
        max_bytes=MAX_FILESIZE_BYTES,
        out_format=out_fmt
    )

    if not result.get("success", False):
        print("Warning: could not meet size constraints.")
    print("Saved to:", result.get("out_path"))
    if "out_size_bytes" in result:
        print("Final size:", human_readable_bytes(result["out_size_bytes"]))
    print("Message:", result.get("message"))
    if "quality_used" in result:
        print("JPEG quality used:", result.get("quality_used"))


if __name__ == "__main__":
    main()
# ...existing code...