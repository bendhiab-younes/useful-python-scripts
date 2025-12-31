"""
ODT to DOCX Converter
Converts OpenDocument Text files (.odt) to Microsoft Word format (.docx)
Uses LibreOffice for conversion (must be installed on the system)
"""

import subprocess
import sys
import os
from pathlib import Path
from tkinter import filedialog
import tkinter as tk


def find_libreoffice():
    """Find LibreOffice installation path on Windows."""
    possible_paths = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return path
    
    return None


def convert_odt_to_docx(input_file, output_dir=None):
    """
    Convert an ODT file to DOCX format.
    
    Args:
        input_file: Path to the input ODT file
        output_dir: Directory for output file (defaults to same as input)
    
    Returns:
        Path to the converted DOCX file, or None if conversion failed
    """
    input_path = Path(input_file).resolve()
    
    if not input_path.exists():
        print(f"Error: File not found: {input_path}")
        return None
    
    if input_path.suffix.lower() != '.odt':
        print(f"Error: File is not an ODT file: {input_path}")
        return None
    
    # Determine output directory
    if output_dir is None:
        output_dir = input_path.parent
    else:
        output_dir = Path(output_dir).resolve()
        output_dir.mkdir(parents=True, exist_ok=True)
    
    # Find LibreOffice
    libreoffice_path = find_libreoffice()
    
    if libreoffice_path is None:
        print("Error: LibreOffice not found. Please install LibreOffice.")
        print("Download from: https://www.libreoffice.org/download/download/")
        return None
    
    # Run LibreOffice conversion
    cmd = [
        libreoffice_path,
        '--headless',
        '--convert-to', 'docx',
        '--outdir', str(output_dir),
        str(input_path)
    ]
    
    try:
        print(f"Converting: {input_path.name}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        
        if result.returncode != 0:
            print(f"Error during conversion: {result.stderr}")
            return None
        
        output_file = output_dir / (input_path.stem + '.docx')
        
        if output_file.exists():
            print(f"Success: Created {output_file}")
            return output_file
        else:
            print("Error: Conversion completed but output file not found")
            return None
            
    except subprocess.TimeoutExpired:
        print("Error: Conversion timed out")
        return None
    except Exception as e:
        print(f"Error: {e}")
        return None


def select_output_folder():
    """Open a dialog to select the output folder."""
    root = tk.Tk()
    root.withdraw()  # Hide the main window
    root.attributes('-topmost', True)  # Bring dialog to front
    
    folder_path = filedialog.askdirectory(
        title="Select Output Folder for Converted Files"
    )
    
    root.destroy()
    return folder_path


def main():
    if len(sys.argv) < 2:
        print("Usage: python odtotdocx.py <input.odt> [more_files.odt]")
        print("\nExamples:")
        print("  python odtotdocx.py document.odt")
        print("  python odtotdocx.py document1.odt document2.odt")
        print("  python odtotdocx.py *.odt")
        sys.exit(1)
    
    # Get all input files from command line arguments
    input_files = sys.argv[1:]
    
    # Expand glob patterns
    from glob import glob
    expanded_files = []
    for pattern in input_files:
        matches = glob(pattern)
        if matches:
            expanded_files.extend(matches)
        else:
            expanded_files.append(pattern)
    
    # Ask user to select output folder
    print("Please select the output folder...")
    output_dir = select_output_folder()
    
    if not output_dir:
        print("No folder selected. Exiting.")
        sys.exit(1)
    
    print(f"Output folder: {output_dir}\n")
    
    success_count = 0
    fail_count = 0
    
    for input_file in expanded_files:
        result = convert_odt_to_docx(input_file, output_dir)
        if result:
            success_count += 1
        else:
            fail_count += 1
    
    print(f"\nConversion complete: {success_count} succeeded, {fail_count} failed")


if __name__ == "__main__":
    main()
