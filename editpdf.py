#!/usr/bin/env python3
"""Remove or insert pages in a PDF, entirely offline.

GUI (default):
    ./editpdf.py

CLI:
    ./editpdf.py remove report.pdf -p 2,5-7
    ./editpdf.py add report.pdf --insert appendix.pdf --at 3 -p 1-2

Requires pypdf:  python3 -m pip install --user pypdf
On macOS, Tk 8.6 or newer is recommended (homebrew's python3.14 has Tk 9.1;
Apple's /usr/bin/python3 still ships the unsupported Tk 8.5).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import tkinter as tk
from collections.abc import Sequence
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    from pypdf import PdfReader, PdfWriter
except ImportError:  # pragma: no cover - environment problem, not logic
    sys.exit(
        "pypdf is not installed for this interpreter.\n"
        f"  {sys.executable}\n"
        "Install it with:\n"
        f"  {sys.executable} -m pip install --user pypdf"
    )


class EditError(Exception):
    """A problem worth showing to the user as-is."""


# --------------------------------------------------------------------------
# Page helpers
# --------------------------------------------------------------------------


def parse_page_spec(spec: str) -> list[int]:
    """Turn "1, 4-6" into [1, 4, 5, 6]. Raises EditError on bad input."""
    pages: list[int] = []
    for chunk in spec.replace(" ", "").split(","):
        if not chunk:
            continue
        if "-" in chunk:
            start, _, end = chunk.partition("-")
            try:
                first, last = int(start), int(end)
            except ValueError:
                raise EditError(f'"{chunk}" is not a page range.') from None
            if first > last:
                first, last = last, first
            if last - first > 100_000:
                raise EditError(f'Range "{chunk}" is too large.')
            pages.extend(range(first, last + 1))
        else:
            try:
                pages.append(int(chunk))
            except ValueError:
                raise EditError(f'"{chunk}" is not a page number.') from None
    if not pages:
        raise EditError("No pages given. Use something like 2 or 1,4-6.")
    return pages


def format_page_list(pages: Sequence[int]) -> str:
    return ", ".join(str(p) for p in pages)


def _open_reader(path: Path, password: str | None) -> PdfReader:
    if not path.is_file():
        raise EditError(f"{path.name} does not exist.")
    try:
        reader = PdfReader(str(path))
    except Exception as exc:
        raise EditError(f"Could not read {path.name}: {exc}") from None

    if reader.is_encrypted:
        # An empty password unlocks PDFs that are encrypted but not locked.
        try:
            unlocked = bool(reader.decrypt(password or ""))
        except Exception:
            unlocked = False
        if not unlocked:
            hint = "the password is wrong" if password else "a password is required"
            raise EditError(f"{path.name} is password-protected: {hint}.")
    return reader


def _copy_metadata(reader: PdfReader, writer: PdfWriter) -> None:
    """Keep title/author/etc. Metadata is cosmetic, never fail an edit over it."""
    try:
        metadata = reader.metadata
        if metadata:
            writer.add_metadata({k: str(v) for k, v in metadata.items()})
    except Exception:
        pass


def _write_atomic(writer: PdfWriter, output: Path, source: Path) -> None:
    """Write next to the target, then swap in. No half-written PDFs."""
    if output.resolve() == source.resolve():
        raise EditError("The output must be a different file from the input.")

    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            dir=str(output.parent), prefix=".editpdf-", suffix=".pdf"
        )
    except OSError as exc:
        reason = exc.strerror or str(exc)
        raise OSError(f"Could not save {output}: {reason}.") from None
    try:
        with os.fdopen(fd, "wb") as handle:
            writer.write(handle)
        # mkstemp creates 0600; give the result normal file permissions.
        try:
            if output.exists():
                mode = output.stat().st_mode & 0o777
            else:
                current_umask = os.umask(0)
                os.umask(current_umask)
                mode = 0o666 & ~current_umask
            os.chmod(temp_name, mode)
        except OSError:
            pass
        os.replace(temp_name, output)
    except OSError as exc:
        Path(temp_name).unlink(missing_ok=True)
        raise OSError(f"Could not save {output}: {exc}") from None
    except BaseException:
        Path(temp_name).unlink(missing_ok=True)
        raise


def _check_range(pages: Sequence[int], total: int, what: str) -> None:
    bad = sorted({p for p in pages if p < 1 or p > total})
    if bad:
        raise EditError(
            f"Page {format_page_list(bad)} does not exist in {what} "
            f"({total} page{'s' if total != 1 else ''})."
        )


# --------------------------------------------------------------------------
# Core operations
# --------------------------------------------------------------------------


def remove_pages(
    input_pdf: str | Path,
    output_pdf: str | Path,
    pages_to_remove: Sequence[int],
    *,
    password: str | None = None,
) -> int:
    """Drop the given 1-based pages. Returns the number of pages left."""
    source, output = Path(input_pdf), Path(output_pdf)
    reader = _open_reader(source, password)
    total = len(reader.pages)
    _check_range(pages_to_remove, total, source.name)

    dropped = set(pages_to_remove)
    keep = [index for index in range(total) if index + 1 not in dropped]
    if not keep:
        raise EditError("That would remove every page, leaving an empty PDF.")

    writer = PdfWriter()
    for index in keep:
        writer.add_page(reader.pages[index])
    _copy_metadata(reader, writer)
    _write_atomic(writer, output, source)
    return len(keep)


def add_pages(
    input_pdf: str | Path,
    output_pdf: str | Path,
    insert_pdf: str | Path,
    insert_pages: Sequence[int] | None = None,
    position: int | None = None,
    *,
    password: str | None = None,
    insert_password: str | None = None,
) -> int:
    """Insert pages from another PDF. 1-based position; None appends."""
    source, output = Path(input_pdf), Path(output_pdf)
    other = Path(insert_pdf)

    reader = _open_reader(source, password)
    insert_reader = _open_reader(other, insert_password)

    total = len(reader.pages)
    insert_total = len(insert_reader.pages)

    picked = list(insert_pages) if insert_pages else list(range(1, insert_total + 1))
    _check_range(picked, insert_total, other.name)

    at = total + 1 if position is None else position
    if not 1 <= at <= total + 1:
        raise EditError(
            f"Insert position {at} is outside 1-{total + 1} "
            f"(1 puts the pages first, {total + 1} puts them last)."
        )

    writer = PdfWriter()
    for index in range(at - 1):
        writer.add_page(reader.pages[index])
    for page_number in picked:
        writer.add_page(insert_reader.pages[page_number - 1])
    for index in range(at - 1, total):
        writer.add_page(reader.pages[index])

    _copy_metadata(reader, writer)
    _write_atomic(writer, output, source)
    return total + len(picked)


# --------------------------------------------------------------------------
# GUI
# --------------------------------------------------------------------------


class PDFEditorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PDF Editor")
        self._last_dir = Path.home()
        self._auto_output = True
        self._pending_pages_job: str | None = None
        self._last_saved: Path | None = None

        self.input_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.op_var = tk.StringVar(value="remove")
        self.remove_var = tk.StringVar()
        self.insert_var = tk.StringVar()
        self.insert_pages_var = tk.StringVar()
        self.at_var = tk.StringVar()
        self.password_var = tk.StringVar()
        self.pages_var = tk.StringVar(value="No file selected")
        self.status_var = tk.StringVar(value="Choose a PDF to begin.")

        self._build_menu()
        self._build_ui()
        self._bind_keys()
        self._sync_mode()
        self._center()
        self.input_var.trace_add("write", self._on_input_changed)
        self.password_var.trace_add("write", self._on_input_changed)

    # -- layout ----------------------------------------------------------

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=16)
        main.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main.columnconfigure(0, weight=1)

        # Source file
        files = ttk.LabelFrame(main, text="PDF", padding=(12, 8, 12, 10))
        files.grid(row=0, column=0, sticky="ew")
        files.columnconfigure(1, weight=1)

        ttk.Label(files, text="Open:").grid(row=0, column=0, sticky="w")
        ttk.Entry(files, textvariable=self.input_var).grid(
            row=0, column=1, sticky="ew", padx=8
        )
        ttk.Button(files, text="Choose...", command=self.browse_input).grid(
            row=0, column=2
        )
        ttk.Label(files, textvariable=self.pages_var).grid(
            row=1, column=1, sticky="w", padx=8, pady=(4, 0)
        )
        ttk.Label(files, text="Password:").grid(
            row=2, column=0, sticky="w", pady=(8, 0)
        )
        ttk.Entry(files, textvariable=self.password_var, show="*").grid(
            row=2, column=1, sticky="ew", padx=8, pady=(8, 0)
        )

        # Operation
        ops = ttk.LabelFrame(main, text="Action", padding=(12, 8, 12, 10))
        ops.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        ops.columnconfigure(0, weight=1)

        choices = ttk.Frame(ops)
        choices.grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(
            choices,
            text="Remove pages",
            value="remove",
            variable=self.op_var,
            command=self._sync_mode,
        ).grid(row=0, column=0)
        ttk.Radiobutton(
            choices,
            text="Insert another PDF",
            value="add",
            variable=self.op_var,
            command=self._sync_mode,
        ).grid(row=0, column=1, padx=(18, 0))

        self.remove_frame = ttk.Frame(ops)
        self.remove_frame.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        self.remove_frame.columnconfigure(1, weight=1)
        ttk.Label(self.remove_frame, text="Pages to remove:").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Entry(self.remove_frame, textvariable=self.remove_var).grid(
            row=0, column=1, sticky="ew", padx=8
        )
        ttk.Label(self.remove_frame, text="Examples: 2   or   1,4-6").grid(
            row=1, column=1, sticky="w", padx=8, pady=(4, 0)
        )

        self.insert_frame = ttk.Frame(ops)
        self.insert_frame.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        self.insert_frame.columnconfigure(1, weight=1)
        ttk.Label(self.insert_frame, text="Insert this PDF:").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Entry(self.insert_frame, textvariable=self.insert_var).grid(
            row=0, column=1, sticky="ew", padx=8
        )
        ttk.Button(
            self.insert_frame, text="Choose...", command=self.browse_insert
        ).grid(row=0, column=2)
        ttk.Label(self.insert_frame, text="Pages from it:").grid(
            row=1, column=0, sticky="w", pady=(8, 0)
        )
        ttk.Entry(self.insert_frame, textvariable=self.insert_pages_var).grid(
            row=1, column=1, sticky="ew", padx=8, pady=(8, 0)
        )
        ttk.Label(self.insert_frame, text="Blank inserts the whole document").grid(
            row=2, column=1, sticky="w", padx=8, pady=(2, 0)
        )
        ttk.Label(self.insert_frame, text="Insert before page:").grid(
            row=3, column=0, sticky="w", pady=(8, 0)
        )
        ttk.Entry(self.insert_frame, textvariable=self.at_var).grid(
            row=3, column=1, sticky="ew", padx=8, pady=(8, 0)
        )
        ttk.Label(
            self.insert_frame, text="1 = at the start, blank = at the end"
        ).grid(row=4, column=1, sticky="w", padx=8, pady=(2, 10))

        # Output
        save = ttk.LabelFrame(main, text="Output", padding=(12, 8, 12, 10))
        save.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        save.columnconfigure(1, weight=1)
        ttk.Label(save, text="Save as:").grid(row=0, column=0, sticky="w")
        ttk.Entry(save, textvariable=self.output_var).grid(
            row=0, column=1, sticky="ew", padx=8
        )
        ttk.Button(save, text="Choose...", command=self.browse_output).grid(
            row=0, column=2
        )

        # Actions + status
        bottom = ttk.Frame(main)
        bottom.grid(row=3, column=0, sticky="ew", pady=(16, 0))
        bottom.columnconfigure(0, weight=1)

        self.reveal_button = ttk.Button(
            bottom, text="Show in Finder", command=self.reveal_output, state="disabled"
        )
        self.reveal_button.grid(row=0, column=0, sticky="w")

        self.run_button = ttk.Button(bottom, text="Save copy", command=self.execute)
        self.run_button.grid(row=0, column=1, sticky="e")

        ttk.Separator(main).grid(row=4, column=0, sticky="ew", pady=(14, 8))
        self.status_label = ttk.Label(
            main, textvariable=self.status_var, wraplength=520, justify="left"
        )
        self.status_label.grid(row=5, column=0, sticky="w")

    def _build_menu(self) -> None:
        if self.root.tk.call("tk", "windowingsystem") != "aqua":
            return
        self.root.option_add("*tearOff", False)
        menubar = tk.Menu(self.root)

        app_menu = tk.Menu(menubar, name="apple")
        app_menu.add_command(label="About PDF Editor", command=self._show_about)
        app_menu.add_separator()
        app_menu.add_command(
            label="Quit PDF Editor", accelerator="Command-Q", command=self.root.destroy
        )
        menubar.add_cascade(menu=app_menu)

        file_menu = tk.Menu(menubar)
        file_menu.add_command(
            label="Open PDF...", accelerator="Command-O", command=self.browse_input
        )
        file_menu.add_command(
            label="Save As...", accelerator="Command-S", command=self.browse_output
        )
        menubar.add_cascade(label="File", menu=file_menu)

        edit_menu = tk.Menu(menubar)
        for label, sequence in (
            ("Cut", "<<Cut>>"),
            ("Copy", "<<Copy>>"),
            ("Paste", "<<Paste>>"),
            ("Select All", "<<SelectAll>>"),
        ):
            edit_menu.add_command(
                label=label, command=lambda seq=sequence: self._forward(seq)
            )
        menubar.add_cascade(label="Edit", menu=edit_menu)

        self.root.configure(menu=menubar)

    def _forward(self, sequence: str) -> None:
        widget = self.root.focus_get()
        if widget is not None:
            widget.event_generate(sequence)

    def _bind_keys(self) -> None:
        self.root.bind("<Return>", lambda _event: self.execute())
        self.root.bind("<Command-o>", lambda _event: self.browse_input())
        self.root.bind("<Command-s>", lambda _event: self.browse_output())
        self.root.bind("<Command-q>", lambda _event: self.root.destroy())

    def _center(self) -> None:
        # Measure with both panels mounted so the window is tall enough for
        # either mode and switching never clips the form.
        self.remove_frame.grid()
        self.insert_frame.grid()
        self.root.update_idletasks()

        width = max(self.root.winfo_reqwidth(), 560)
        height = self.root.winfo_reqheight()
        x = (self.root.winfo_screenwidth() - width) // 2
        y = (self.root.winfo_screenheight() - height) // 3

        self._sync_mode()
        self.root.update_idletasks()
        self.root.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
        self.root.minsize(width, height)

    # -- behaviour -------------------------------------------------------

    def _on_input_changed(self, *_args: object) -> None:
        if self._pending_pages_job is not None:
            self.root.after_cancel(self._pending_pages_job)
        self._pending_pages_job = self.root.after(250, self._after_input_change)

    def _after_input_change(self) -> None:
        self._pending_pages_job = None
        self._refresh_pages()
        self._autofill_output()

    def _sync_mode(self) -> None:
        removing = self.op_var.get() == "remove"
        if removing:
            self.insert_frame.grid_remove()
            self.remove_frame.grid()
        else:
            self.remove_frame.grid_remove()
            self.insert_frame.grid()

    def browse_input(self) -> None:
        name = filedialog.askopenfilename(
            title="Open PDF",
            initialdir=str(self._last_dir),
            filetypes=[("PDF documents", "*.pdf"), ("All files", "*.*")],
        )
        if not name:
            return
        path = Path(name)
        self._last_dir = path.parent
        self.input_var.set(str(path))
        self._refresh_pages()
        self._autofill_output()

    def browse_insert(self) -> None:
        name = filedialog.askopenfilename(
            title="Choose the PDF to insert",
            initialdir=str(self._last_dir),
            filetypes=[("PDF documents", "*.pdf"), ("All files", "*.*")],
        )
        if name:
            path = Path(name)
            self._last_dir = path.parent
            self.insert_var.set(str(path))

    def browse_output(self) -> None:
        suggestion = self.output_var.get().strip() or self._default_output()
        suggested_path = Path(suggestion).expanduser() if suggestion else None
        start_dir = (
            suggested_path.parent
            if suggested_path is not None and suggested_path.parent.is_dir()
            else self._last_dir
        )
        name = filedialog.asksaveasfilename(
            title="Save PDF as",
            initialdir=str(start_dir),
            initialfile=suggested_path.name if suggested_path else "output.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF documents", "*.pdf")],
        )
        if name:
            path = Path(name)
            self._last_dir = path.parent
            self._auto_output = False
            self.output_var.set(str(path))

    def _default_output(self) -> str:
        source = self.input_var.get().strip()
        if not source:
            return ""
        path = Path(source).expanduser()
        return str(path.with_name(f"{path.stem}_edited.pdf"))

    def _autofill_output(self) -> None:
        if self._auto_output or not self.output_var.get().strip():
            default = self._default_output()
            if default:
                self.output_var.set(default)
                self._auto_output = True

    def _refresh_pages(self) -> None:
        raw = self.input_var.get().strip()
        if not raw:
            self.pages_var.set("No file selected")
            return
        path = Path(raw).expanduser()
        if not path.is_file():
            self.pages_var.set("File not found")
            return
        try:
            reader = PdfReader(str(path))
            if reader.is_encrypted and not reader.decrypt(self.password_var.get() or ""):
                self.pages_var.set("Password-protected")
                return
            count = len(reader.pages)
        except Exception as exc:
            message = str(exc).splitlines()[0]
            if len(message) > 70:
                message = f"{message[:67]}..."
            self.pages_var.set(f"Cannot read: {message}")
            return
        self.pages_var.set(f"{count} page{'s' if count != 1 else ''}")

    def _show_about(self) -> None:
        messagebox.showinfo(
            "About PDF Editor",
            "PDF Editor\n\n"
            "Remove pages or insert pages from another PDF.\n"
            "Everything stays on this Mac - nothing is uploaded.",
        )

    def reveal_output(self) -> None:
        if sys.platform != "darwin":
            return
        if self._last_saved is not None and self._last_saved.exists():
            subprocess.run(["open", "-R", str(self._last_saved)], check=False)

    # -- actions ---------------------------------------------------------

    def execute(self) -> None:
        source_text = self.input_var.get().strip()
        if not source_text:
            self._fail("Choose a PDF first.")
            return
        source = Path(source_text).expanduser()
        if not source.is_file():
            self._fail(f"{source} is not a file.")
            return

        output_text = self.output_var.get().strip() or self._default_output()
        if not output_text:
            self._fail("Choose where to save the result.")
            return
        output = Path(output_text).expanduser()

        if output.exists() and not messagebox.askyesno(
            "Replace file?", f"{output.name} already exists.\nReplace it?"
        ):
            self.status_var.set("Cancelled - nothing was written.")
            return

        self.run_button.configure(state="disabled")
        self.status_var.set("Working...")
        self.root.update_idletasks()
        try:
            password = self.password_var.get() or None
            if self.op_var.get() == "remove":
                pages = parse_page_spec(self.remove_var.get())
                left = remove_pages(source, output, pages, password=password)
                summary = (
                    f"Removed {len(pages)} page{'s' if len(pages) != 1 else ''}"
                    f" - {left} left."
                )
            else:
                insert_text = self.insert_var.get().strip()
                if not insert_text:
                    raise EditError("Choose the PDF you want to insert.")
                insert_path = Path(insert_text).expanduser()
                picked = (
                    parse_page_spec(self.insert_pages_var.get())
                    if self.insert_pages_var.get().strip()
                    else None
                )
                position_text = self.at_var.get().strip()
                try:
                    position = int(position_text) if position_text else None
                except ValueError:
                    raise EditError("'Insert before page' must be a number.") from None
                total = add_pages(
                    source, output, insert_path, picked, position, password=password
                )
                summary = f"Now {total} pages."
        except EditError as exc:
            message = str(exc)
            if self.op_var.get() == "add" and "password-protected" in message:
                message += (
                    "\n\nEncrypted PDFs can be inserted with the command line:"
                    " --insert-password."
                )
            self._fail(message)
            return
        except Exception as exc:  # unexpected, still no traceback in the user's face
            self._fail(f"Unexpected error: {type(exc).__name__}: {exc}")
            return
        finally:
            self.run_button.configure(state="normal")

        self._last_saved = output
        self.reveal_button.configure(state="normal")
        self.status_var.set(f"{summary} Saved to {output.name}.")

    def _fail(self, message: str) -> None:
        self.status_var.set(message)
        messagebox.showerror("PDF Editor", message)


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------

LEGACY_HINT = """\
This script no longer takes positional arguments.

Use one of:
  editpdf.py remove INPUT.pdf -p 2,5-7 [-o OUTPUT.pdf]
  editpdf.py add INPUT.pdf --insert OTHER.pdf --at 3 -p 1-2 [-o OUTPUT.pdf]
"""


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="editpdf.py",
        description="Remove or insert PDF pages. Run with no arguments for the GUI.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  editpdf.py\n"
            "  editpdf.py remove report.pdf -p 2,5-7\n"
            "  editpdf.py add report.pdf --insert appendix.pdf --at 3 -p 1-2\n"
        ),
    )
    subparsers = parser.add_subparsers(dest="command")

    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("input", type=Path, help="PDF to edit")
    shared.add_argument(
        "-o",
        "--output",
        type=Path,
        help="where to save (default: <name>_edited.pdf next to the input)",
    )
    shared.add_argument("--password", help="password for the input PDF")
    shared.add_argument(
        "--overwrite", action="store_true", help="replace the output file if it exists"
    )

    remove = subparsers.add_parser(
        "remove", parents=[shared], help="remove pages from a PDF"
    )
    remove.add_argument(
        "-p", "--pages", required=True, metavar="SPEC", help="pages, e.g. 2 or 1,4-6"
    )

    add = subparsers.add_parser("add", parents=[shared], help="insert pages from another PDF")
    add.add_argument("--insert", required=True, type=Path, help="PDF to insert")
    add.add_argument(
        "-p",
        "--pages",
        metavar="SPEC",
        help="pages of the inserted PDF to use (default: all)",
    )
    add.add_argument(
        "--at",
        type=int,
        metavar="N",
        help="insert before page N (1 = start, default = end)",
    )
    add.add_argument("--insert-password", help="password for the inserted PDF")

    return parser


def _run_cli(args: argparse.Namespace) -> int:
    source: Path = args.input
    output: Path = args.output or source.with_name(f"{source.stem}_edited.pdf")

    if not source.is_file():
        raise EditError(f"{source} does not exist.")
    if output.exists() and not args.overwrite:
        raise EditError(f"{output} already exists. Pass --overwrite to replace it.")

    if args.command == "remove":
        pages = parse_page_spec(args.pages)
        left = remove_pages(source, output, pages, password=args.password)
        print(f"Removed {len(pages)} page(s); {left} remain. Saved to {output}")
    else:
        picked = parse_page_spec(args.pages) if args.pages else None
        if args.at is not None and args.at < 1:
            raise EditError("--at must be 1 or greater.")
        total = add_pages(
            source,
            output,
            args.insert,
            picked,
            args.at,
            password=args.password,
            insert_password=args.insert_password,
        )
        print(f"Inserted pages; the result has {total} pages. Saved to {output}")
    return 0


def _looks_like_old_syntax(argv: Sequence[str]) -> bool:
    return (
        len(argv) >= 3
        and argv[2].lower() in {"remove", "add"}
        and argv[0].lower().endswith(".pdf")
    )


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if _looks_like_old_syntax(argv):
        print(LEGACY_HINT, file=sys.stderr)
        return 2

    args = _build_parser().parse_args(argv)

    if args.command is None:
        return _run_gui()

    try:
        return _run_cli(args)
    except EditError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Unexpected error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


def _run_gui() -> int:
    if tk.TkVersion < 8.6:
        print(
            f"Note: this interpreter uses Tk {tk.TkVersion}, which Apple no longer "
            "supports. For the native-looking interface, run with python3.14.",
            file=sys.stderr,
        )
    try:
        root = tk.Tk(className="PDFEditor")
    except tk.TclError as exc:
        print(f"Could not start the interface: {exc}", file=sys.stderr)
        return 1
    PDFEditorApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
