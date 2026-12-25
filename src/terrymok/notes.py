"""Offline passage search over explicitly selected personal notes."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import re

from sklearn.metrics.pairwise import cosine_similarity

from terrymok.features import build_features


MAX_NOTE_BYTES = 2_000_000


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


def read_note(path, budget):
    with path.open("rb") as stream:
        raw = stream.read(budget + 1)
    if len(raw) > budget:
        raise ValueError("Для одного поиска выберите до 2 МБ текста.")
    try:
        return raw.decode("utf-8-sig"), len(raw)
    except UnicodeDecodeError:
        raise ValueError(f"Сохраните файл в UTF-8: {path.name}") from None


def source_view(hit, offset):
    """Resolve the selected passage against the current on-disk note."""
    content, _ = read_note(hit.path, MAX_NOTE_BYTES)
    lines = content.splitlines()
    start = hit.line - 1
    expected = hit.text.split("\n")
    if lines[start:start + len(expected)] != expected:
        matches = [i for i, line in enumerate(lines)
                   if line == expected[0] and lines[i:i + len(expected)] == expected]
        if len(matches) != 1:
            raise ValueError("Заметка изменилась. Обновите заметки и повторите поиск.")
        start = matches[0]
    return "\n".join(lines), start + offset + 1


def result_offset(hit, query, *, exact, all_words):
    if exact:
        text = hit.text.casefold()
        return text.count("\n", 0, text.index(query.casefold()))
    if all_words:
        terms = query.casefold().split()
        return next(i for i, line in enumerate(hit.text.casefold().split("\n"))
                    if any(term in line for term in terms))
    return 0


def display_note(view, path, content, line):
    from tkinter.scrolledtext import ScrolledText

    view.title(f"{path.name} | Строка {line}")
    view.geometry("780x540")
    text = ScrolledText(view, wrap="word")
    text.pack(fill="both", expand=True)
    text.insert("1.0", content)
    anchor = f"{line}.0"
    text.tag_add("target", anchor, f"{anchor} lineend")
    text.tag_configure("target", background="#ffe39b", foreground="#242018")
    text.mark_set("insert", anchor)
    text.configure(state="disabled")
    text.after_idle(text.see, anchor)
    text.focus_set()
    view.bind("<Escape>", lambda _: view.destroy())


class NoteSearch:
    def __init__(self, paths):
        self.passages = []
        total = 0
        self.paths = tuple(dict.fromkeys(Path(path).resolve() for path in paths))
        for path in self.paths:
            if path.suffix.lower() not in {".md", ".txt"}:
                raise ValueError(f"Выберите файл .md или .txt: {path.name}")
            # Bound memory before reading or constructing character n-grams.
            content, size = read_note(path, MAX_NOTE_BYTES - total)
            total += size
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

    def load(files, *, refresh=False):
        nonlocal index
        try:
            index = NoteSearch(files)
        except (OSError, ValueError) as error:
            if refresh:
                status.set("Не удалось обновить заметки. Поиск использует прежние версии файлов.")
            messagebox.showerror("Не удалось открыть заметки", str(error), parent=root)
            return
        refresh_button.state(["!disabled"])
        status.set(f"Файлов: {len(index.paths)}. Фрагментов для поиска: {len(index.passages)}.")
        if refresh and entry.get().strip():
            find()
        else:
            show("")
        entry.focus_set()

    def choose():
        files = filedialog.askopenfilenames(filetypes=[("Заметки", "*.txt *.md")])
        if files:
            load(files)

    buttons = []

    def open_hit(hit, offset):
        try:
            content, line = source_view(hit, offset)
        except (OSError, ValueError) as error:
            messagebox.showerror("Не удалось открыть заметку", str(error), parent=root)
            return
        display_note(tk.Toplevel(root), hit.path, content, line)

    def show(value, hits=()):
        output.configure(state="normal")
        for button in buttons:
            button.destroy()
        buttons.clear()
        output.delete("1.0", "end")
        output.insert("1.0", value)
        for hit in hits:
            offset = result_offset(hit, entry.get(), exact=mode.get() == "exact",
                                   all_words=mode.get() == "all_words")
            button = ttk.Button(output, text=f"Открыть на строке {hit.line + offset}",
                                command=lambda h=hit, n=offset: open_hit(h, n))
            buttons.append(button)
            output.window_create("end", window=button)
            output.insert("end", f"  {hit.path}\n{hit.text}\n\n")
        output.configure(state="disabled")
        output.yview_moveto(0)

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
        show("" if hits else "Совпадений нет.", hits)

    file_actions = ttk.Frame(panel)
    file_actions.pack(anchor="w")
    ttk.Button(file_actions, text="Выбрать файлы", command=choose).pack(side="left")
    refresh_button = ttk.Button(file_actions, text="Обновить заметки", state="disabled",
                                command=lambda: load(index.paths, refresh=True))
    refresh_button.pack(side="left", padx=6)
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
    parser.add_argument("--open-result", type=int, choices=range(1, 6), metavar="N",
                        help="Open result N (1 to 5) in the local note viewer")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--exact", action="store_true", help="Find a literal phrase, ignoring case")
    modes.add_argument("--all-words", action="store_true", help="Find every query term in any order")
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if args.query is None and not args.files and args.open_result is None:
        window(exact=args.exact, all_words=args.all_words)
        return
    if args.query is None or not args.files:
        parser.error("Pass --query and at least one note file, or launch without arguments.")
    try:
        hits = NoteSearch(args.files).search(args.query, exact=args.exact, all_words=args.all_words)
        print(format_hits(hits))
        if args.open_result is not None:
            if args.open_result > len(hits):
                parser.exit(1, f"Нет результата с номером {args.open_result}.\n")
            hit = hits[args.open_result - 1]
            offset = result_offset(hit, args.query, exact=args.exact, all_words=args.all_words)
            content, line = source_view(hit, offset)
            try:
                import tkinter as tk
            except ImportError:
                parser.exit(1, "Для просмотра заметки нужен Tk.\n")
            try:
                view = tk.Tk()
            except tk.TclError:
                parser.exit(1, "Для просмотра заметки нужен графический сеанс с Tk.\n")
            display_note(view, hit.path, content, line)
            view.mainloop()
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
