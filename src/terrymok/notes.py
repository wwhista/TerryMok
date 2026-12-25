"""Offline passage search over explicitly selected personal notes."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import re

from sklearn.metrics.pairwise import cosine_similarity

from terrymok.features import build_features


@dataclass(frozen=True)
class Passage:
    path: Path
    line: int
    text: str


def passages(path, content):
    """Split at blank lines, or after eight lines in longer paragraphs."""
    block = []
    for number, line in enumerate(content.splitlines() + [""], start=1):
        if block and (not line.strip() or len(block) == 8):
            yield Passage(path, number - len(block), "\n".join(block))
            block = []
        if line.strip():
            block.append(line)


class NoteSearch:
    def __init__(self, paths):
        self.passages = []
        total = 0
        for path in dict.fromkeys(Path(path).resolve() for path in paths):
            if path.suffix.lower() not in {".md", ".txt"}:
                raise ValueError(f"Выберите файл .md или .txt: {path.name}")
            # Bound memory before reading or constructing character n-grams.
            remaining = 2_000_000 - total
            with path.open("rb") as stream:
                raw = stream.read(remaining + 1)
            total += len(raw)
            if total > 2_000_000:
                raise ValueError("Для одного поиска выберите до 2 МБ текста.")
            try:
                content = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise ValueError(f"Сохраните файл в UTF-8: {path.name}") from None
            self.passages.extend(passages(path, content))
        if not self.passages:
            raise ValueError("В выбранных файлах нет текста.")
        self.features = None

    def _build_index(self):
        documents = [p.text for p in self.passages]
        has_words = any(re.search(r"\b\w\w+\b", doc) for doc in documents)
        features = build_features("word_char" if has_words else "char")
        self.matrix = features.fit_transform(documents)
        self.features = features

    def search(self, query, limit=5, *, exact=False, all_words=False):
        if not query.strip():
            raise ValueError("Введите описание проблемы.")
        if exact and all_words:
            raise ValueError("Выберите один режим поиска.")
        if exact or all_words:
            folded = query.casefold()
            terms = folded.split() if all_words else [folded]
            hits = []
            for part in self.passages:
                text = part.text.casefold()
                if all(term in text for term in terms):
                    hits.append(part)
            return hits[:limit]
        if self.features is None:
            self._build_index()
        scores = cosine_similarity(self.features.transform([query]), self.matrix)[0]
        ranked = scores.argsort(kind="stable")[::-1]
        return [self.passages[i] for i in ranked if scores[i] > 0][:limit]


def window(*, exact=False, all_words=False):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from tkinter.scrolledtext import ScrolledText

    root = tk.Tk()
    root.title("TerryMok | Поиск в своих заметках")
    root.geometry("780x540")
    panel = ttk.Frame(root, padding=16)
    panel.pack(fill="both", expand=True)
    index = None
    status = tk.StringVar(value="Выберите технические заметки в формате TXT или Markdown.")
    mode = tk.StringVar(value="exact" if exact else "all_words" if all_words else "similar")

    def choose():
        nonlocal index
        files = filedialog.askopenfilenames(filetypes=[("Заметки", "*.txt *.md")])
        if files:
            try:
                index = NoteSearch(files)
            except (OSError, ValueError) as error:
                messagebox.showerror("Не удалось открыть заметки", str(error))
                return
            show("")
            status.set(f"Файлов: {len(files)}. Фрагментов для поиска: {len(index.passages)}.")
            entry.focus_set()

    def show(value):
        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", value)
        output.configure(state="disabled")

    def find(*_):
        if index is None:
            choose()
            if index is None:
                return
        try:
            hits = index.search(entry.get(), exact=mode.get() == "exact",
                                all_words=mode.get() == "all_words")
        except ValueError as error:
            show(str(error))
            return
        show(format_hits(hits))

    ttk.Button(panel, text="Выбрать файлы", command=choose).pack(anchor="w")
    ttk.Label(panel, textvariable=status).pack(anchor="w", pady=6)
    ttk.Label(panel, text="Какую проблему вы решали?").pack(anchor="w")
    entry = ttk.Entry(panel)
    entry.pack(fill="x")
    entry.bind("<Return>", find)
    modes = ttk.Frame(panel)
    modes.pack(anchor="w")
    for value, label in (("similar", "По описанию"), ("exact", "Точная фраза"),
                         ("all_words", "Все слова")):
        ttk.Radiobutton(modes, text=label, variable=mode, value=value,
                        command=lambda: find() if index and entry.get().strip() else show("")).pack(side="left")
    ttk.Button(panel, text="Найти запись", command=find).pack(anchor="w", pady=8)
    output = ScrolledText(panel, wrap="word", state="disabled")
    output.pack(fill="both", expand=True)
    root.mainloop()


def format_hits(hits):
    return "\n\n".join(f"{p.path}:{p.line}\n{p.text}" for p in hits) or "Совпадений нет."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query", help="Search files from the command line")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--exact", action="store_true", help="Find a literal phrase, ignoring case")
    modes.add_argument("--all-words", action="store_true", help="Find every query term in any order")
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if args.query is None and not args.files:
        window(exact=args.exact, all_words=args.all_words)
        return
    if args.query is None or not args.files:
        parser.error("Pass --query and at least one note file, or launch without arguments.")
    try:
        hits = NoteSearch(args.files).search(args.query, exact=args.exact, all_words=args.all_words)
        print(format_hits(hits))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
