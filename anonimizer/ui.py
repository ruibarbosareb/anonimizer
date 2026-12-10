"""Janela única: escolher ficheiros ou uma pasta, anonimizar e ler o texto."""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

from anonimizer.detect import DEFAULT_ENABLED
from anonimizer.pipeline import collect, run_batch

NAVY = "#0F1720"
BLUE = "#165FF2"
INK = "#1C2430"
MUTED = "#5C6B7A"
PAPER = "#F4F6F8"
LINE = "#E2E6EA"

_KINDS = (
    ("pessoa", "Pessoas"),
    ("email", "Emails"),
    ("telefone", "Telefones"),
    ("nif", "NIF"),
    ("niss", "NISS"),
    ("cc", "Cartão de cidadão"),
    ("utente", "Utente SNS"),
    ("ip", "IP"),
    ("mac", "MAC"),
    ("morada", "Moradas"),
    ("local", "Locais"),
    ("codigo_postal", "Códigos postais"),
    ("coordenadas", "Coordenadas"),
    ("iban", "IBAN"),
    ("cartao", "Cartões"),
    ("organizacao", "Organizações"),
)

_FILETYPES = (
    ("Documentos", "*.pdf *.png *.jpg *.jpeg *.tif *.tiff *.webp *.xlsx *.csv"),
    ("PDF", "*.pdf"),
    ("Imagens", "*.png *.jpg *.jpeg *.tif *.tiff *.webp"),
    ("Folhas", "*.xlsx *.csv"),
)


class App:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Rebortec anonymizer")
        self.root.configure(bg=PAPER)
        self.root.minsize(760, 560)
        self.root.geometry("880x640")
        self.files: list[Path] = []
        self.root_folder: Path | None = None
        self.results: list = []
        self.queue: queue.Queue = queue.Queue()
        self.cancel: threading.Event | None = None
        self.running = False
        self._auto_output = True
        self._setting_output = False
        self._images = []
        self.output_var = tk.StringVar()
        self.output_var.trace_add("write", self._output_edited)
        self.status_var = tk.StringVar(value="O original não é alterado.")
        self._build()
        self.root.after(100, self._poll)
        threading.Thread(target=self._look_for_update, daemon=True).start()

    def _build(self) -> None:
        self._icon()
        header = tk.Frame(self.root, bg=NAVY, height=56)
        header.pack(fill="x")
        header.pack_propagate(False)
        logo = self._logo()
        if logo is not None:
            tk.Label(header, image=logo, bg=NAVY).pack(side="left", padx=16, pady=8)

        bar = tk.Frame(self.root, bg=PAPER)
        bar.pack(fill="x", padx=16, pady=(14, 4))
        self._plain(bar, "Escolher ficheiros", self._pick_files).pack(side="left")
        self._plain(bar, "Escolher pasta", self._pick_folder).pack(side="left", padx=(8, 0))
        self.primary_label = None
        self.primary = self._primary(bar, "Anonimizar", self._on_primary)
        self.primary.pack(side="left", padx=(16, 0))
        self.open_button = self._plain(bar, "Abrir pasta", self._open_folder)
        self.open_button.pack(side="right")
        self.open_button.configure(state="disabled")

        self.update_label = tk.Label(
            self.root,
            text="",
            bg="#E8F0FF",
            fg=INK,
            anchor="w",
            padx=16,
            pady=6,
        )
        self.status_label = tk.Label(
            self.root, textvariable=self.status_var, bg=PAPER, fg=MUTED, anchor="w"
        )
        self.status_label.pack(fill="x", padx=16)

        body = tk.PanedWindow(self.root, orient="horizontal", bg=LINE, sashwidth=4, bd=0)
        body.pack(fill="both", expand=True, padx=16, pady=8)
        left = tk.Frame(body, bg=PAPER)
        right = tk.Frame(body, bg=PAPER)
        body.add(left, stretch="always", minsize=280)
        body.add(right, stretch="always", minsize=280)
        self.list = tk.Listbox(
            left,
            activestyle="none",
            bg="white",
            fg=INK,
            highlightthickness=1,
            highlightbackground=LINE,
            selectbackground=BLUE,
            selectforeground="white",
            font=("Helvetica", 12),
            bd=0,
        )
        scroll = tk.Scrollbar(left, command=self.list.yview)
        self.list.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.list.pack(side="left", fill="both", expand=True)
        self.list.bind("<<ListboxSelect>>", self._show_preview)
        tk.Label(right, text="Texto anonimizado", bg=PAPER, fg=MUTED, anchor="w").pack(fill="x")
        self.preview = tk.Text(
            right,
            wrap="word",
            bg="white",
            fg=INK,
            font=("Helvetica", 12),
            highlightthickness=1,
            highlightbackground=LINE,
            bd=0,
            padx=8,
            pady=8,
        )
        self.preview.pack(fill="both", expand=True, pady=(4, 0))
        self.preview.configure(state="disabled")

        self.more_button = self._plain(self.root, "Mais opções", self._toggle_more)
        self.more_button.pack(anchor="w", padx=16, pady=(0, 8))
        self.more = tk.Frame(self.root, bg=PAPER)
        self.kind_vars = {}
        checks = tk.Frame(self.more, bg=PAPER)
        checks.pack(fill="x", padx=16)
        for index, (kind, title) in enumerate(_KINDS):
            var = tk.BooleanVar(value=kind in DEFAULT_ENABLED)
            self.kind_vars[kind] = var
            tk.Checkbutton(
                checks,
                text=title,
                variable=var,
                bg=PAPER,
                fg=INK,
                activebackground=PAPER,
                anchor="w",
            ).grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 24), pady=1)
        dest = tk.Frame(self.more, bg=PAPER)
        dest.pack(fill="x", padx=16, pady=(8, 12))
        tk.Label(dest, text="Pasta de saída", bg=PAPER, fg=INK).pack(side="left")
        tk.Entry(dest, textvariable=self.output_var, bg="white", fg=INK, highlightthickness=1).pack(
            side="left", fill="x", expand=True, padx=8
        )
        self._plain(dest, "Escolher", self._pick_output).pack(side="left")

    def run(self) -> None:
        self.root.mainloop()

    def _pick_files(self) -> None:
        if self.running:
            return
        chosen = filedialog.askopenfilenames(title="Escolher ficheiros", filetypes=_FILETYPES)
        if not chosen:
            return
        self.root_folder = None
        self._set_files([Path(path) for path in chosen])

    def _pick_folder(self) -> None:
        if self.running:
            return
        chosen = filedialog.askdirectory(title="Escolher pasta")
        if not chosen:
            return
        self.root_folder = Path(chosen)
        files, _root = collect([self.root_folder])
        self._set_files(files)

    def _set_files(self, files: list[Path]) -> None:
        self.files = files
        self.results = [None] * len(files)
        self.list.delete(0, "end")
        for path in files:
            self.list.insert("end", self._rel(path))
        count = len(files)
        noun = "ficheiro" if count == 1 else "ficheiros"
        self.status_var.set(
            f"{count} {noun}. O original não é alterado." if count else "Nenhum ficheiro suportado."
        )
        self._set_preview("")
        if self._auto_output and files:
            folder = self.root_folder.parent if self.root_folder else files[0].parent
            self._set_output(folder / "anonimizado")
        self.open_button.configure(state="disabled")

    def _on_primary(self) -> None:
        if self.running:
            if self.cancel is not None:
                self.cancel.set()
                self.status_var.set("A cancelar no fim deste ficheiro…")
            return
        if not self.files:
            self.status_var.set("Escolhe ficheiros ou uma pasta.")
            return
        output = Path(self.output_var.get()).expanduser()
        if not str(output):
            return
        self.running = True
        self.cancel = threading.Event()
        self.primary_label.configure(text="Cancelar")
        self.open_button.configure(state="disabled")
        enabled = {kind for kind, var in self.kind_vars.items() if var.get()}
        selection = (list(self.files), self.root_folder)

        def work() -> None:
            batch = run_batch(
                selection,
                output,
                enabled,
                on_item=lambda index, total, source, result: self.queue.put(
                    ("item", index, total, source, result)
                ),
                cancel=self.cancel,
            )
            self.queue.put(("done", batch))

        threading.Thread(target=work, daemon=True).start()

    def _poll(self) -> None:
        while True:
            try:
                message = self.queue.get_nowait()
            except queue.Empty:
                break
            if message[0] == "update":
                self._show_update(message[1])
            elif message[0] == "item":
                _kind, index, total, source, result = message
                name = source.name
                if result is None:
                    self.status_var.set(f"{index} de {total} — {name}")
                else:
                    self.results[index - 1] = result
                    self.list.delete(index - 1)
                    self.list.insert(index - 1, f"{self._rel(source)}  —  {result.line}")
            else:
                batch = message[1]
                self.running = False
                self.primary_label.configure(text="Anonimizar")
                done = len(batch.files)
                errors = sum(1 for item in batch.files if item.error)
                text = f"{done} ficheiros. {errors} erros." if errors else f"{done} ficheiros."
                if batch.cancelled:
                    text = f"Cancelado. {text}"
                if batch.warning:
                    text = f"{text} {batch.warning}"
                self.status_var.set(text)
                if batch.output_dir.is_dir():
                    self.open_button.configure(state="normal")
        self.root.after(100, self._poll)

    def _look_for_update(self) -> None:
        from anonimizer.update import available_update, notice

        tag = available_update()
        if tag:
            self.queue.put(("update", notice(tag)))

    def _show_update(self, text: str) -> None:
        self.update_label.configure(text=text)
        if not self.update_label.winfo_ismapped():
            self.update_label.pack(fill="x", before=self.status_label)

    def _show_preview(self, _event=None) -> None:
        selected = self.list.curselection()
        if not selected:
            return
        result = self.results[selected[0]]
        if result is None:
            self._set_preview("")
            return
        if result.error or result.preview is None or not result.preview.is_file():
            self._set_preview(result.line)
            return
        text = result.preview.read_text(encoding="utf-8")
        if len(text) > 4000:
            text = text[:4000] + "\n…"
        self._set_preview(text)

    def _set_preview(self, text: str) -> None:
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", text)
        self.preview.configure(state="disabled")

    def _toggle_more(self) -> None:
        if self.more.winfo_ismapped():
            self.more.pack_forget()
            return
        self.more.pack(fill="x")

    def _pick_output(self) -> None:
        chosen = filedialog.askdirectory(title="Pasta de saída")
        if chosen:
            self._auto_output = False
            self._set_output(Path(chosen))

    def _output_edited(self, *_args) -> None:
        if not self._setting_output:
            self._auto_output = False

    def _set_output(self, path: Path) -> None:
        self._setting_output = True
        self.output_var.set(str(path))
        self._setting_output = False

    def _open_folder(self) -> None:
        path = Path(self.output_var.get()).expanduser()
        if not path.is_dir():
            return
        if sys.platform == "darwin":
            subprocess.run(["open", str(path)], check=False)
        elif sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
        else:
            subprocess.run(["xdg-open", str(path)], check=False)

    def _rel(self, path: Path) -> str:
        if self.root_folder is not None:
            try:
                return str(path.resolve().relative_to(self.root_folder.resolve()))
            except ValueError:
                pass
        return path.name

    def _icon(self) -> None:
        icon = _asset("icon.png")
        if icon is None:
            return
        try:
            from PIL import Image, ImageTk

            image = Image.open(icon)
            resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
            image = image.resize((128, 128), resample)
            photo = ImageTk.PhotoImage(image)
            self._images.append(photo)
            self.root.iconphoto(True, photo)
        except Exception:
            return

    def _logo(self):
        logo = _asset("logo.png")
        if logo is None:
            return None
        try:
            from PIL import Image, ImageTk
        except Exception:
            return None
        image = Image.open(logo)
        resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS")
        height = 36
        width = max(1, int(image.width * height / image.height))
        image = image.resize((width, height), resample)
        photo = ImageTk.PhotoImage(image)
        self._images.append(photo)
        return photo

    def _plain(self, parent, text, command):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg="white",
            fg=INK,
            activeforeground=INK,
            relief="flat",
            highlightthickness=1,
            highlightbackground=LINE,
            padx=10,
            pady=4,
        )

    def _primary(self, parent, text, command):
        frame = tk.Frame(parent, bg=BLUE, cursor="hand2")
        label = tk.Label(
            frame,
            text=text,
            bg=BLUE,
            fg="white",
            padx=14,
            pady=6,
            font=("Helvetica", 13, "bold"),
            cursor="hand2",
        )
        label.pack()
        label.bind("<Button-1>", lambda _event: command())
        frame.bind("<Button-1>", lambda _event: command())
        self.primary_label = label
        return frame


def _asset(name: str) -> Path | None:
    roots = [
        Path(__file__).resolve().parent.parent / "assets",
        Path(sys.argv[0]).resolve().parent / "assets",
        Path(sys.argv[0]).resolve().parent.parent / "Resources" / "assets",
    ]
    for root in roots:
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None


def main() -> None:
    App().run()
