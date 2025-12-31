import sys
import img2pdf
import tkinter as tk
from tkinter import filedialog, messagebox
import os

def jpeg_to_pdf(input_jpeg, output_pdf):
    try:
        with open(input_jpeg, "rb") as image_file:
            pdf_bytes = img2pdf.convert(image_file.read())
        with open(output_pdf, "wb") as pdf_file:
            pdf_file.write(pdf_bytes)
        messagebox.showinfo("Success", f"Converted {input_jpeg} to {output_pdf}")
    except Exception as e:
        messagebox.showerror("Error", str(e))

def select_input():
    file_path = filedialog.askopenfilename(filetypes=[("JPEG files", "*.jpg *.jpeg")])
    if file_path:
        input_entry.delete(0, tk.END)
        input_entry.insert(0, file_path)

def convert():
    input_jpeg = input_entry.get()
    if not input_jpeg:
        messagebox.showwarning("Warning", "Please select an input file.")
        return
    # Generate output path by replacing extension with .pdf
    base, _ = os.path.splitext(input_jpeg)
    output_pdf = base + ".pdf"
    jpeg_to_pdf(input_jpeg, output_pdf)

# GUI setup
root = tk.Tk()
root.title("JPEG to PDF Converter")

tk.Label(root, text="Input JPEG:").grid(row=0, column=0, padx=10, pady=10)
input_entry = tk.Entry(root, width=50)
input_entry.grid(row=0, column=1, padx=10, pady=10)
tk.Button(root, text="Browse", command=select_input).grid(row=0, column=2, padx=10, pady=10)

tk.Button(root, text="Convert", command=convert).grid(row=1, column=1, pady=20)

root.mainloop()