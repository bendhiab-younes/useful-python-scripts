import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from pypdf import PdfReader, PdfWriter

def remove_pages(input_pdf, output_pdf, pages_to_remove):
    reader = PdfReader(input_pdf)
    writer = PdfWriter()
    
    for page_num in range(len(reader.pages)):
        if page_num + 1 not in pages_to_remove:  # Pages are 1-indexed
            writer.add_page(reader.pages[page_num])
    
    with open(output_pdf, 'wb') as f:
        writer.write(f)

def add_pages(input_pdf, output_pdf, insert_pdf, insert_pages, position):
    reader = PdfReader(input_pdf)
    insert_reader = PdfReader(insert_pdf)
    writer = PdfWriter()
    
    # Add pages before insertion point
    for i in range(position - 1):
        writer.add_page(reader.pages[i])
    
    # Add insert pages
    for page_num in insert_pages:
        writer.add_page(insert_reader.pages[page_num - 1])
    
    # Add remaining pages
    for i in range(position - 1, len(reader.pages)):
        writer.add_page(reader.pages[i])
    
    with open(output_pdf, 'wb') as f:
        writer.write(f)

class PDFEditorGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("PDF Editor")
        
        # Input PDF
        tk.Label(root, text="Input PDF:").grid(row=0, column=0)
        self.input_entry = tk.Entry(root, width=50)
        self.input_entry.grid(row=0, column=1)
        tk.Button(root, text="Browse", command=self.browse_input).grid(row=0, column=2)
        
        # Output PDF
        tk.Label(root, text="Output PDF:").grid(row=1, column=0)
        self.output_entry = tk.Entry(root, width=50)
        self.output_entry.grid(row=1, column=1)
        tk.Button(root, text="Browse", command=self.browse_output).grid(row=1, column=2)
        
        # Operation
        self.operation = tk.StringVar(value="remove")
        tk.Radiobutton(root, text="Remove Pages", variable=self.operation, value="remove").grid(row=2, column=0)
        tk.Radiobutton(root, text="Add Pages", variable=self.operation, value="add").grid(row=2, column=1)
        
        # Remove Pages
        tk.Label(root, text="Pages to Remove (comma-separated):").grid(row=3, column=0)
        self.remove_entry = tk.Entry(root, width=50)
        self.remove_entry.grid(row=3, column=1)
        
        # Add Pages
        tk.Label(root, text="Insert PDF:").grid(row=4, column=0)
        self.insert_entry = tk.Entry(root, width=50)
        self.insert_entry.grid(row=4, column=1)
        tk.Button(root, text="Browse", command=self.browse_insert).grid(row=4, column=2)
        
        tk.Label(root, text="Position to Insert:").grid(row=5, column=0)
        self.position_entry = tk.Entry(root, width=50)
        self.position_entry.grid(row=5, column=1)
        
        tk.Label(root, text="Pages to Add (comma-separated):").grid(row=6, column=0)
        self.add_entry = tk.Entry(root, width=50)
        self.add_entry.grid(row=6, column=1)
        
        # Execute Button
        tk.Button(root, text="Execute", command=self.execute).grid(row=7, column=1)
    
    def browse_input(self):
        filename = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if filename:
            self.input_entry.delete(0, tk.END)
            self.input_entry.insert(0, filename)
    
    def browse_output(self):
        filename = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if filename:
            self.output_entry.delete(0, tk.END)
            self.output_entry.insert(0, filename)
    
    def browse_insert(self):
        filename = filedialog.askopenfilename(filetypes=[("PDF files", "*.pdf")])
        if filename:
            self.insert_entry.delete(0, tk.END)
            self.insert_entry.insert(0, filename)
    
    def execute(self):
        input_pdf = self.input_entry.get()
        output_pdf = self.output_entry.get()
        op = self.operation.get()
        
        if not input_pdf or not output_pdf:
            messagebox.showerror("Error", "Please select input and output PDFs.")
            return
        
        try:
            if op == "remove":
                pages = [int(p.strip()) for p in self.remove_entry.get().split(',') if p.strip()]
                remove_pages(input_pdf, output_pdf, pages)
                messagebox.showinfo("Success", f"Pages {pages} removed and saved to {output_pdf}")
            elif op == "add":
                insert_pdf = self.insert_entry.get()
                position = int(self.position_entry.get())
                pages = [int(p.strip()) for p in self.add_entry.get().split(',') if p.strip()]
                add_pages(input_pdf, output_pdf, insert_pdf, pages, position)
                messagebox.showinfo("Success", f"Pages {pages} added and saved to {output_pdf}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

if __name__ == "__main__":
    if len(sys.argv) > 1:
        # CLI mode
        input_pdf = sys.argv[1]
        output_pdf = sys.argv[2]
        operation = sys.argv[3]
        
        if operation == "remove":
            pages_to_remove = [int(p) for p in sys.argv[4:]]
            remove_pages(input_pdf, output_pdf, pages_to_remove)
            print(f"Pages {pages_to_remove} removed from {input_pdf} and saved to {output_pdf}")
        elif operation == "add":
            insert_pdf = sys.argv[4]
            position = int(sys.argv[5])
            insert_pages = [int(p) for p in sys.argv[6:]]
            add_pages(input_pdf, output_pdf, insert_pdf, insert_pages, position)
            print(f"Pages {insert_pages} from {insert_pdf} added to {input_pdf} at position {position} and saved to {output_pdf}")
        else:
            print("Invalid operation. Use 'remove' or 'add'.")
    else:
        # GUI mode
        root = tk.Tk()
        app = PDFEditorGUI(root)
        root.mainloop()