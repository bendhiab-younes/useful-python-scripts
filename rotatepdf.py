import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pypdf import PdfReader, PdfWriter
import os


class PDFRotatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Rotator")
        self.root.geometry("500x400")
        self.root.resizable(True, True)
        
        self.pdf_path = None
        self.pdf_reader = None
        self.total_pages = 0
        
        self.setup_ui()
    
    def setup_ui(self):
        # Main frame
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # File selection frame
        file_frame = ttk.LabelFrame(main_frame, text="PDF File", padding="10")
        file_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.file_label = ttk.Label(file_frame, text="No file selected", wraplength=400)
        self.file_label.pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        ttk.Button(file_frame, text="Browse", command=self.browse_file).pack(side=tk.RIGHT)
        
        # Page info frame
        info_frame = ttk.LabelFrame(main_frame, text="PDF Info", padding="10")
        info_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.info_label = ttk.Label(info_frame, text="Total pages: -")
        self.info_label.pack(anchor=tk.W)
        
        # Page selection frame
        pages_frame = ttk.LabelFrame(main_frame, text="Page Selection", padding="10")
        pages_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.page_option = tk.StringVar(value="all")
        
        ttk.Radiobutton(pages_frame, text="All pages", variable=self.page_option, 
                        value="all", command=self.toggle_page_entry).pack(anchor=tk.W)
        ttk.Radiobutton(pages_frame, text="Specific pages", variable=self.page_option,
                        value="specific", command=self.toggle_page_entry).pack(anchor=tk.W)
        
        self.pages_entry_frame = ttk.Frame(pages_frame)
        self.pages_entry_frame.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Label(self.pages_entry_frame, text="Pages (e.g., 1,3,5-7):").pack(side=tk.LEFT)
        self.pages_entry = ttk.Entry(self.pages_entry_frame, width=30, state="disabled")
        self.pages_entry.pack(side=tk.LEFT, padx=(5, 0))
        
        # Rotation frame
        rotation_frame = ttk.LabelFrame(main_frame, text="Rotation", padding="10")
        rotation_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(rotation_frame, text="Rotation angle:").pack(side=tk.LEFT)
        
        self.rotation_angle = tk.StringVar(value="90")
        rotation_combo = ttk.Combobox(rotation_frame, textvariable=self.rotation_angle,
                                       values=["90", "180", "270"], state="readonly", width=10)
        rotation_combo.pack(side=tk.LEFT, padx=(10, 0))
        
        ttk.Label(rotation_frame, text="degrees (clockwise)").pack(side=tk.LEFT, padx=(5, 0))
        
        # Buttons frame
        buttons_frame = ttk.Frame(main_frame)
        buttons_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(buttons_frame, text="Rotate & Save As...", 
                   command=self.rotate_and_save).pack(side=tk.RIGHT)
        ttk.Button(buttons_frame, text="Preview Info", 
                   command=self.preview_info).pack(side=tk.RIGHT, padx=(0, 10))
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM, pady=(10, 0))
    
    def browse_file(self):
        filepath = filedialog.askopenfilename(
            title="Select PDF file",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if filepath:
            self.pdf_path = filepath
            self.file_label.config(text=os.path.basename(filepath))
            self.load_pdf_info()
    
    def load_pdf_info(self):
        try:
            self.pdf_reader = PdfReader(self.pdf_path)
            self.total_pages = len(self.pdf_reader.pages)
            self.info_label.config(text=f"Total pages: {self.total_pages}")
            self.status_var.set(f"Loaded: {os.path.basename(self.pdf_path)}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load PDF: {str(e)}")
            self.pdf_path = None
            self.pdf_reader = None
            self.total_pages = 0
            self.info_label.config(text="Total pages: -")
    
    def toggle_page_entry(self):
        if self.page_option.get() == "specific":
            self.pages_entry.config(state="normal")
        else:
            self.pages_entry.config(state="disabled")
    
    def parse_page_selection(self):
        """Parse page selection string and return list of page indices (0-based)"""
        if self.page_option.get() == "all":
            return list(range(self.total_pages))
        
        pages_str = self.pages_entry.get().strip()
        if not pages_str:
            return list(range(self.total_pages))
        
        pages = set()
        parts = pages_str.split(",")
        
        for part in parts:
            part = part.strip()
            if "-" in part:
                try:
                    start, end = part.split("-")
                    start = int(start.strip())
                    end = int(end.strip())
                    for p in range(start, end + 1):
                        if 1 <= p <= self.total_pages:
                            pages.add(p - 1)  # Convert to 0-based
                except ValueError:
                    continue
            else:
                try:
                    p = int(part)
                    if 1 <= p <= self.total_pages:
                        pages.add(p - 1)  # Convert to 0-based
                except ValueError:
                    continue
        
        return sorted(list(pages))
    
    def preview_info(self):
        if not self.pdf_reader:
            messagebox.showwarning("Warning", "Please select a PDF file first.")
            return
        
        pages_to_rotate = self.parse_page_selection()
        angle = self.rotation_angle.get()
        
        if not pages_to_rotate:
            messagebox.showwarning("Warning", "No valid pages selected.")
            return
        
        # Convert to 1-based for display
        pages_display = [p + 1 for p in pages_to_rotate]
        if len(pages_display) > 10:
            pages_str = f"{pages_display[:5]}...{pages_display[-5:]}"
        else:
            pages_str = str(pages_display)
        
        info = f"Pages to rotate: {pages_str}\n"
        info += f"Total pages to rotate: {len(pages_to_rotate)}\n"
        info += f"Rotation angle: {angle}° clockwise"
        
        messagebox.showinfo("Rotation Preview", info)
    
    def rotate_and_save(self):
        if not self.pdf_reader:
            messagebox.showwarning("Warning", "Please select a PDF file first.")
            return
        
        pages_to_rotate = self.parse_page_selection()
        
        if not pages_to_rotate:
            messagebox.showwarning("Warning", "No valid pages selected.")
            return
        
        angle = int(self.rotation_angle.get())
        
        # Ask for save location
        default_name = os.path.splitext(os.path.basename(self.pdf_path))[0] + "_rotated.pdf"
        save_path = filedialog.asksaveasfilename(
            title="Save rotated PDF as",
            defaultextension=".pdf",
            initialfile=default_name,
            filetypes=[("PDF files", "*.pdf")]
        )
        
        if not save_path:
            return
        
        try:
            self.status_var.set("Rotating pages...")
            self.root.update()
            
            writer = PdfWriter()
            
            for i in range(self.total_pages):
                page = self.pdf_reader.pages[i]
                if i in pages_to_rotate:
                    page.rotate(angle)
                writer.add_page(page)
            
            with open(save_path, "wb") as output_file:
                writer.write(output_file)
            
            self.status_var.set("Done!")
            messagebox.showinfo("Success", f"PDF saved successfully!\n{save_path}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save PDF: {str(e)}")
            self.status_var.set("Error occurred")


def main():
    root = tk.Tk()
    app = PDFRotatorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
