# Find a fix in your own notes

When a problem comes back, describe the symptom to find the passage where you wrote down the fix. TerryMok searches UTF-8 Markdown and plain text on your computer. Each result includes the original passage, file path and starting line. The selected files and search index stay local. Closing the window discards the in-memory index.

In the project Python environment, run:

```powershell
.venv\Scripts\python -m terrymok.notes
```

The desktop window needs Tk. Select one or more files, enter a symptom in the language of your notes and press Enter. To use the same search from a terminal:

```powershell
.venv\Scripts\python -m terrymok.notes --query "headset crackles" .\audio.md .\repairs.txt
```

Replace the example paths with your own notes. Each selection supports up to 2 MB of UTF-8 text in total. The index uses TerryMok's word and character TF-IDF features. It ranks passages by cosine similarity and shows up to five with positive overlap. Character fragments can match misspellings. Unrelated passages can share fragments too, so check the source before applying a fix.

The first product question is whether an individual can recover a previously saved fix faster this way than with their usual text search. To test it, record a symptom from memory before looking up the known passage. Compare the time to find it and whether the correct passage appears in the first three results. Keep the notes on the participant's computer.
