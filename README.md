# Useful Python Scripts

Privacy-first tools that run locally—no uploading your files to sketchy websites.

---

## compress_files.py
Batch-compress files (images, PDFs) according to presets or CLI flags.
- Dependencies: `pip install pillow pypdf img2pdf`
- Quick steps: 1) Place files in a folder. 2) Run `python compress_files.py --input folder --output out`. 3) Check `out`.

## compressImage.py
Resize and compress a single image.
- Dependencies: `pip install pillow`
- Quick steps: `python compressImage.py input.jpg output.jpg --width 1024`.

## editpdf.py
Remove or insert pages in PDFs, via a native GUI or the command line.
- Dependencies: `python3 -m pip install --user pypdf`
- GUI: `python3 editpdf.py`
- Remove: `python3 editpdf.py remove input.pdf -p 2,4` (writes `input_edited.pdf`)
- Insert: `python3 editpdf.py add input.pdf --insert appendix.pdf --at 3 -p 1-2`
- `-o/--output` sets the destination, `--password` opens protected PDFs, `--overwrite` replaces an existing output.
- On macOS, prefer `python3.14` (Tk 9.1) over `/usr/bin/python3` (unsupported Tk 8.5).

## imagetotext.py
Extract text (OCR) from images. GUI/CLI variants may be present.
- Dependencies: Tesseract OCR installed + `pip install pillow pytesseract`
- Quick steps: `python imagetotext.py input.png` → saves `input.txt`.

## jpegtopdf.py
Convert one or more JPEGs to a single PDF.
- Dependencies: `pip install img2pdf`
- Quick steps: `python jpegtopdf.py img1.jpg img2.jpg -o out.pdf`.

## odtotdocx.py
Convert `.odt` documents to `.docx` using LibreOffice headless conversion.
- Dependencies: LibreOffice installed (soffice CLI available)
- Quick steps: `python odtotdocx.py document.odt` → outputs `document.docx`.

## rotatepdf.py
Rotate pages in a PDF by specified angles.
- Dependencies: `pip install pypdf`
- Quick steps: `python rotatepdf.py input.pdf --angle 90 --pages all`.

## wifidisconnfakeicon.py
Local/test script for a fake Wi‑Fi disconnect icon (sensitive/private). Not tracked in Git by default.
- Dependencies: none (script is local/test); ignore in repo via `.gitignore`.
- Quick steps: Keep this file local; run only if you know its behavior: `python wifidisconnfakeicon.py`.

---

Dependencies (global):
- `pip install pillow pytesseract img2pdf pypdf`
- Install Tesseract OCR separately if using OCR features.
- Install LibreOffice for `odtotdocx.py` conversion.

Notes:
- These examples assume Python 3.8+. Adjust commands for your environment.

- If a script has its own help, run `python <script>.py --help` for details.

// todo : to add youtube dowloder
