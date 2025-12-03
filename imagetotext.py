import os
import shutil
import platform
from tkinter import Tk, filedialog, messagebox, ttk, Label, Button, Frame, StringVar
from PIL import Image
import pytesseract

def check_tesseract():
    """Check if Tesseract is installed and set the path."""
    tesseract_path = None
    # Try system PATH
    which_path = shutil.which('tesseract')
    if which_path:
        tesseract_path = which_path
    # On Windows, check common locations
    elif platform.system() == 'Windows':
        common_paths = [
            r'C:\Program Files\Tesseract-OCR\tesseract.exe',
            r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe'
        ]
        for path in common_paths:
            if os.path.exists(path):
                tesseract_path = path
                break
    if tesseract_path:
        pytesseract.pytesseract.tesseract_cmd = tesseract_path
        return True
    else:
        messagebox.showerror("Error", "Tesseract is not installed. Please install it from https://github.com/tesseract-ocr/tesseract")
        return False

def extract_text(image_path):
    """Extract text from image using OCR."""
    try:
        img = Image.open(image_path)
        text = pytesseract.image_to_string(img)
        return text
    except Exception as e:
        messagebox.showerror("Error", f"Failed to extract text: {str(e)}")
        return None

def save_text(text, output_path):
    """Save text to file."""
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(text)
        messagebox.showinfo("Success", f"Text saved to {output_path}")
    except Exception as e:
        messagebox.showerror("Error", f"Failed to save text: {str(e)}")

class ImageToTextGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Image to Text Converter")
        self.root.geometry("500x350")
        self.root.resizable(False, False)
        
        self.image_path = None
        self.output_folder = None
        
        # Variables for labels
        self.image_var = StringVar(value="No image selected")
        self.folder_var = StringVar(value="No folder selected (will use image folder)")
        self.status_var = StringVar(value="Ready")
        
        # Main frame
        main_frame = Frame(root, padx=20, pady=20)
        main_frame.pack(fill="both", expand=True)
        
        # Title
        Label(main_frame, text="Image to Text Converter", font=("Arial", 16, "bold")).pack(pady=(0, 20))
        
        # Image selection
        Label(main_frame, text="Select Image:").pack(anchor="w")
        Button(main_frame, text="Browse Image", command=self.select_image).pack(pady=(0, 5))
        Label(main_frame, textvariable=self.image_var, fg="blue").pack(anchor="w", pady=(0, 10))
        
        # Folder selection
        Label(main_frame, text="Select Output Folder (optional):").pack(anchor="w")
        Button(main_frame, text="Browse Folder", command=self.select_folder).pack(pady=(0, 5))
        Label(main_frame, textvariable=self.folder_var, fg="blue").pack(anchor="w", pady=(0, 20))
        
        # Convert button
        self.convert_btn = Button(main_frame, text="Convert to Text", command=self.convert, bg="green", fg="white")
        self.convert_btn.pack(pady=(0, 10))
        
        # Status label
        Label(main_frame, textvariable=self.status_var, fg="gray").pack(anchor="w")
        
        # Quit button
        Button(main_frame, text="Quit", command=root.quit).pack(side="bottom", pady=(20, 0))
    
    def select_image(self):
        filetypes = [('Image files', '*.jpg *.jpeg *.png *.bmp *.tiff'), ('All files', '*.*')]
        self.image_path = filedialog.askopenfilename(filetypes=filetypes)
        if self.image_path:
            self.image_var.set(f"Selected: {os.path.basename(self.image_path)}")
            self.status_var.set("Image selected")
        else:
            self.status_var.set("No image selected")
    
    def select_folder(self):
        self.output_folder = filedialog.askdirectory()
        if self.output_folder:
            self.folder_var.set(f"Selected: {self.output_folder}")
            self.status_var.set("Output folder selected")
        else:
            self.status_var.set("No folder selected (will use image folder)")
    
    def convert(self):
        if not self.image_path:
            messagebox.showwarning("Warning", "Please select an image file.")
            return
        self.convert_btn.config(state="disabled")
        self.status_var.set("Checking Tesseract...")
        self.root.update()
        if not check_tesseract():
            self.convert_btn.config(state="normal")
            return
        self.status_var.set("Extracting text...")
        self.root.update()
        text = extract_text(self.image_path)
        if text is None:
            self.convert_btn.config(state="normal")
            return
        self.status_var.set("Saving text...")
        self.root.update()
        if not self.output_folder:
            self.output_folder = os.path.dirname(self.image_path)
        base_name = os.path.splitext(os.path.basename(self.image_path))[0]
        output_path = os.path.join(self.output_folder, f"{base_name}.txt")
        save_text(text, output_path)
        self.status_var.set("Done")
        self.convert_btn.config(state="normal")

if __name__ == "__main__":
    root = Tk()
    app = ImageToTextGUI(root)
    root.mainloop()