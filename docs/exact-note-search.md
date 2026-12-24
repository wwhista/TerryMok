# Find an exact phrase

If you remember a device code or a phrase from a note, select **Точная фраза** in the search window. Entering `E.42` finds passages containing `E.42` or `e.42`. Punctuation, spacing and word order are literal. A phrase must occur within one passage. Results follow file and passage order, up to five per query. An empty result means the phrase was absent from the loaded passages.

```powershell
.venv\Scripts\python -m terrymok.notes --exact --query "E.42" .\repairs.md
```

Clear the checkbox to look for related wording or a misspelling in the same files. The first similarity query builds the TF-IDF index, and later queries reuse it. [Opening your notes](note-search.md)

To compare time to a verified answer in TerryMok and your usual notes app, try the [four-task local trial](note-search-trial.md).
