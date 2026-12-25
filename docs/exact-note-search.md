# Find an exact phrase

If you remember a device code or a phrase from a note, select **Точная фраза** in the search window. Entering `E.42` finds passages containing `E.42` or `e.42`. Punctuation, spacing and word order are literal. A phrase must occur within one passage. Results follow file and passage order, up to five per query. An empty result means the phrase was absent from the loaded passages.

```powershell
.venv\Scripts\python -m terrymok.notes --exact --query "E.42" .\repairs.md
```

Select **Все слова** when you remember several terms in a different order. For example, `USB E.42` finds a passage containing “E.42 after reconnecting the USB cable”. Each space-separated term must occur somewhere in the same passage. Matching ignores case, preserves punctuation and accepts parts of words, so `connect` also matches `reconnecting`. Results follow source order. From the command line, use `--all-words` in place of `--exact`.

Select **По описанию** to look for related wording or a misspelling in the same files. The first similarity query builds the TF-IDF index, and later queries reuse it. [Opening your notes](note-search.md)

To compare time to a verified answer in TerryMok and your usual notes app, try the [four-task local trial](note-search-trial.md).

## Open the source line

Each desktop result has an **Открыть на строке** button. It opens the complete note in a read-only window and highlights the line. Exact search jumps to the first occurrence of the phrase. All-words search jumps to the first line containing any requested term in the matching passage. Similarity search highlights the start of the ranked passage. Press Escape to return to the results.

The viewer reads the current file. If the passage moved, TerryMok looks for its text at a unique new location. When the passage itself changes or its new location is ambiguous, click **Обновить заметки** in the search window. This rereads all selected files and repeats your current query in the same mode. If any file cannot be loaded, the status tells you the search still uses the previous versions. You can restore the file and retry or choose a different set of notes.

From the command line, add `--open-result 2` to a search command to open the second result in the same viewer. This requires a graphical desktop with Tk.
