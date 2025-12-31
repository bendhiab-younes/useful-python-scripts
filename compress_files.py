"""
compress_files.py
A script to compress multiple PDF or image files (JPG, PNG) to between 450KB and 499KB.
Supports batch processing with file dialog selection.

Requirements:
- Pillow (PIL) installed: pip install pillow
- PyMuPDF (fitz) installed: pip install PyMuPDF
- pypdf installed: pip install pypdf
- Works on Windows; uses tkinter for file dialogs
"""

import io
import os
import sys
from typing import List, Optional, Dict

try:
    from PIL import Image, ImageOps
except ImportError:
    print("Pillow is required. Install with: pip install pillow")
    sys.exit(1)

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None
    print("PyMuPDF is recommended for PDF compression. Install with: pip install PyMuPDF")

try:
    from pypdf import PdfReader, PdfWriter
except ImportError:
    print("pypdf is required. Install with: pip install pypdf")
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
TARGET_MIN_KB: int = 350
TARGET_MAX_KB: int = 500
SKIP_THRESHOLD_KB: int = 500  # Skip files already under this size
TARGET_MIN_BYTES: int = TARGET_MIN_KB * 1024
TARGET_MAX_BYTES: int = TARGET_MAX_KB * 1024
SKIP_THRESHOLD_BYTES: int = SKIP_THRESHOLD_KB * 1024
DEFAULT_OUTPUT_FORMAT: str = "JPEG"  # "JPEG" or "PNG"
JPEG_QUALITY_RANGE: tuple[int, int] = (95, 10)  # search range for JPEG quality (high -> low)
PNG_COMPRESS_LEVELS = (9,)  # try best compression first
OUTPUT_PREFIX: str = "x_compressed_"
# -------------------------

def ask_for_files() -> List[str]:
    """Show a file-open dialog for multiple files. Return list of selected filepaths."""
    if filedialog is None:
        # Fallback to CLI prompt
        files = input("Enter file paths separated by commas: ").strip()
        return [f.strip() for f in files.split(',') if f.strip()]

    root = tk.Tk()
    root.withdraw()
    filetypes = [("Supported files", "*.pdf;*.jpg;*.jpeg;*.png"), ("PDF files", "*.pdf"), ("Image files", "*.jpg;*.jpeg;*.png"), ("All files", "*.*")]
    filenames = filedialog.askopenfilenames(title="Select files to compress (PDF, JPG, PNG)", filetypes=filetypes)
    root.destroy()
    return list(filenames) if filenames else []

def default_output_path_from_input(input_path: str, prefix: str = OUTPUT_PREFIX) -> str:
    directory = os.path.dirname(input_path)
    filename = os.path.basename(input_path)
    new_filename = f"{prefix}{filename}"
    return os.path.join(directory, new_filename)

def compress_image(
    input_path: str,
    output_path: Optional[str] = None,
    max_bytes: int = TARGET_MAX_BYTES,
    min_bytes: int = TARGET_MIN_BYTES,
    out_format: str = DEFAULT_OUTPUT_FORMAT,
) -> Dict:
    """
    Compress an image to between min_bytes and max_bytes.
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

    # Resize image if too large - try multiple size reductions
    img_resized = img
    original_size = img.size
    scale_factors = [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2]
    
    # Quick check of original file size
    original_file_size = os.path.getsize(input_path)
    if original_file_size > max_bytes * 3:  # Much larger than target
        # Start with more aggressive scaling
        scale_factors = [0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.15]

    if not output_path:
        output_path = default_output_path_from_input(input_path, OUTPUT_PREFIX)

    # Try to produce output within target range
    if out_format == "JPEG":
        # Try different sizes with quality adjustments
        for scale in scale_factors:
            if scale < 1.0:
                new_width = int(original_size[0] * scale)
                new_height = int(original_size[1] * scale)
                img_resized = img.resize((new_width, new_height), Image.LANCZOS)
            else:
                img_resized = img
            
            # Binary search for best quality that fits in target range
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
                    img_resized.save(buf, format="JPEG", quality=mid, optimize=True, progressive=True)
                except OSError:
                    # In case optimize/progressive not compatible
                    buf = io.BytesIO()
                    img_resized.save(buf, format="JPEG", quality=mid)
                size = buf.tell()
                
                if min_bytes <= size <= max_bytes:
                    # Perfect! Within target range
                    best_bytes = buf.getvalue()
                    best_q = mid
                    break
                elif size < min_bytes:
                    # Too small, increase quality
                    best_bytes = buf.getvalue()
                    best_q = mid
                    low = mid + 1
                else:
                    # Too large, decrease quality
                    high = mid - 1

            if best_bytes is not None and min_bytes <= len(best_bytes) <= max_bytes:
                # Found a size/quality combo in target range
                with open(output_path, "wb") as f:
                    f.write(best_bytes)
                final_size = os.path.getsize(output_path)
                return {"success": True, "out_path": output_path, "out_size_bytes": final_size, 
                       "message": "OK", "quality_used": best_q, "scale_used": scale}
        
        # If nothing worked in target range, try to get as close as possible to max_bytes
        best_result = None
        best_diff = float('inf')
        
        for scale in [0.5, 0.4, 0.3, 0.2, 0.15]:
            new_width = int(original_size[0] * scale)
            new_height = int(original_size[1] * scale)
            img_resized = img.resize((new_width, new_height), Image.LANCZOS)
            
            for quality in range(85, 9, -5):
                buf = io.BytesIO()
                img_resized.save(buf, format="JPEG", quality=quality, optimize=True)
                size = buf.tell()
                
                if min_bytes <= size <= max_bytes:
                    with open(output_path, "wb") as f:
                        f.write(buf.getvalue())
                    final_size = os.path.getsize(output_path)
                    return {"success": True, "out_path": output_path, "out_size_bytes": final_size, 
                           "message": "OK", "quality_used": quality, "scale_used": scale}
                
                diff = abs(size - max_bytes)
                if diff < best_diff:
                    best_diff = diff
                    best_result = (buf.getvalue(), quality, scale, size)
        
        # Use best result found
        if best_result:
            with open(output_path, "wb") as f:
                f.write(best_result[0])
            final_size = os.path.getsize(output_path)
            success = min_bytes <= final_size <= max_bytes
            msg = "OK" if success else f"Closest achievable: {final_size} bytes"
            return {"success": success, "out_path": output_path, "out_size_bytes": final_size, 
                   "message": msg, "quality_used": best_result[1], "scale_used": best_result[2]}

    else:  # PNG
        # PNG typically produces larger files, so fallback to JPEG
        return compress_image(input_path=input_path, output_path=output_path, max_bytes=max_bytes, 
                            min_bytes=min_bytes, out_format="JPEG")

def compress_pdf(input_path: str, output_path: Optional[str] = None, 
                max_bytes: int = TARGET_MAX_BYTES, min_bytes: int = TARGET_MIN_BYTES) -> Dict:
    """
    Compress a PDF to between min_bytes and max_bytes.
    Returns a dict with keys: success (bool), out_path, out_size_bytes, message.
    """
    if not output_path:
        output_path = default_output_path_from_input(input_path, OUTPUT_PREFIX)

    try:
        if fitz:
            original_size = os.path.getsize(input_path)
            
            # Start with gentle compression and gradually increase
            # Build a comprehensive list of compression attempts
            compression_levels = []
            
            # For very large files (>5MB), start more aggressive
            if original_size > 5 * 1024 * 1024:
                for img_size in range(1400, 300, -100):
                    for quality in range(85, 39, -5):
                        compression_levels.append((img_size, quality))
            # For large files (>2MB), moderate compression
            elif original_size > 2 * 1024 * 1024:
                for img_size in range(1600, 400, -100):
                    for quality in range(90, 44, -5):
                        compression_levels.append((img_size, quality))
            # For smaller files, be very gentle
            else:
                for img_size in range(2000, 600, -100):
                    for quality in range(95, 54, -5):
                        compression_levels.append((img_size, quality))
            
            best_result = None
            best_diff = float('inf')
            target_size = (min_bytes + max_bytes) // 2  # Aim for middle of range
            
            for attempt_num, (max_img_size, jpeg_quality) in enumerate(compression_levels):
                temp_output = output_path + f".tmp{attempt_num}"
                
                try:
                    doc = fitz.open(input_path)
                    
                    for page_num, page in enumerate(doc):
                        images = page.get_images(full=True)
                        for img_index, img in enumerate(images):
                            xref = img[0]
                            try:
                                base_img = doc.extract_image(xref)
                                img_bytes = base_img["image"]
                                img_pil = Image.open(io.BytesIO(img_bytes))
                                
                                # Convert to RGB if necessary
                                if img_pil.mode not in ("RGB", "L"):
                                    img_pil = img_pil.convert("RGB")
                                
                                # Only resize if image is larger than threshold
                                if img_pil.width > max_img_size or img_pil.height > max_img_size:
                                    img_pil.thumbnail((max_img_size, max_img_size), Image.LANCZOS)
                                
                                # Save as compressed JPEG
                                buf = io.BytesIO()
                                img_pil.save(buf, format='JPEG', quality=jpeg_quality, optimize=True)
                                compressed_bytes = buf.getvalue()
                                
                                # Replace image in PDF
                                img_rect = page.get_image_rects(xref)[0] if page.get_image_rects(xref) else page.rect
                                page.delete_image(xref)
                                page.insert_image(img_rect, stream=compressed_bytes)
                            except Exception as e:
                                continue
                    
                    doc.save(temp_output, deflate=True, garbage=4, clean=True)
                    doc.close()
                    
                    temp_size = os.path.getsize(temp_output)
                    
                    # Check if we hit the target range
                    if min_bytes <= temp_size <= max_bytes:
                        # Perfect! Use this one
                        if os.path.exists(output_path):
                            os.remove(output_path)
                        os.rename(temp_output, output_path)
                        
                        # Clean up other temp files
                        for i in range(attempt_num + 1):
                            temp_file = output_path + f".tmp{i}"
                            if os.path.exists(temp_file):
                                try:
                                    os.remove(temp_file)
                                except:
                                    pass
                        
                        return {"success": True, "out_path": output_path, "out_size_bytes": temp_size, 
                               "message": "OK", "img_size": max_img_size, "quality": jpeg_quality}
                    
                    # Track best attempt (closest to target)
                    diff = abs(temp_size - target_size)
                    if diff < best_diff and temp_size <= max_bytes:
                        best_diff = diff
                        if best_result:
                            try:
                                os.remove(best_result[0])
                            except:
                                pass
                        best_result = (temp_output, temp_size, max_img_size, jpeg_quality)
                    else:
                        # Not the best, remove temp file
                        try:
                            os.remove(temp_output)
                        except:
                            pass
                    
                    # If file is now smaller than minimum, we've compressed too much - stop
                    if temp_size < min_bytes:
                        break
                        
                except Exception as e:
                    if os.path.exists(temp_output):
                        try:
                            os.remove(temp_output)
                        except:
                            pass
                    continue
            
            # Use best result if we have one
            if best_result:
                temp_file, final_size, img_size, quality = best_result
                if os.path.exists(output_path):
                    os.remove(output_path)
                os.rename(temp_file, output_path)
                
                success = min_bytes <= final_size <= max_bytes
                msg = "OK" if success else f"Closest achievable: {final_size / 1024:.1f} KB"
                return {"success": success, "out_path": output_path, "out_size_bytes": final_size, 
                       "message": msg, "img_size": img_size, "quality": quality}
            
            return {"success": False, "message": "Could not compress PDF to target range"}
            
        else:
            # Fallback to pypdf with compression
            reader = PdfReader(input_path)
            writer = PdfWriter()
            
            for page in reader.pages:
                page.compress_content_streams()
                writer.add_page(page)
            
            with open(output_path, 'wb') as f:
                writer.write(f)
                
            final_size = os.path.getsize(output_path)
            success = min_bytes <= final_size <= max_bytes
            msg = "OK" if success else f"Final size: {final_size / 1024:.1f} KB"
            return {"success": success, "out_path": output_path, "out_size_bytes": final_size, "message": msg}
    except Exception as e:
        return {"success": False, "message": f"Cannot compress PDF: {e}"}

def human_readable_bytes(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB"

def process_file(input_path: str) -> None:
    """Process a single file: compress if needed."""
    _, ext = os.path.splitext(input_path.lower())
    original_size = os.path.getsize(input_path)
    print(f"Processing: {input_path} ({human_readable_bytes(original_size)})")

    # Skip if file is already under 500KB
    if original_size < SKIP_THRESHOLD_BYTES:
        print(f"File already under {SKIP_THRESHOLD_KB} KB, skipping.")
        return

    if ext in (".jpg", ".jpeg", ".png"):
        result = compress_image(input_path=input_path, max_bytes=TARGET_MAX_BYTES, 
                               min_bytes=TARGET_MIN_BYTES, out_format=DEFAULT_OUTPUT_FORMAT)
    elif ext == ".pdf":
        result = compress_pdf(input_path=input_path, max_bytes=TARGET_MAX_BYTES, min_bytes=TARGET_MIN_BYTES)
    else:
        print("Unsupported file type, skipping.")
        return

    if not result.get("success", False):
        print("Warning: could not meet size constraints.")
    print("Saved to:", result.get("out_path"))
    if "out_size_bytes" in result:
        final_kb = result["out_size_bytes"] / 1024
        print(f"Final size: {human_readable_bytes(result['out_size_bytes'])} ({final_kb:.1f} KB)")
    print("Message:", result.get("message"))
    if "quality_used" in result:
        print("JPEG quality used:", result.get("quality_used"))
    print("-" * 40)

def main():
    print(f"Compress files to {TARGET_MIN_KB}-{TARGET_MAX_KB} KB")
    print(f"Skipping files already under {SKIP_THRESHOLD_KB} KB")
    files = ask_for_files()
    if not files:
        print("No files selected. Exiting.")
        return

    for file_path in files:
        if not os.path.exists(file_path):
            print(f"File not found: {file_path}")
            continue
        process_file(file_path)

if __name__ == "__main__":
    main()