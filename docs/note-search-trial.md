# How long does it take to recover a saved fix?

Run this comparison on your own computer with four problems you have previously solved. The timer includes typing, trying another query, opening results and checking the answer. It excludes preparing the notes and launching the apps.

1. Load the same Markdown or text files in TerryMok and in the app you usually search with. Keep both windows open. Familiarize yourself with both on a separate practice task.
2. Before seeing the tool order, write down four different tasks on paper. For tasks 1 and 2, describe a symptom in your own words. For tasks 3 and 4, use a code or phrase you remember. Within each pair, choose two similarly hard tasks with answers in different notes. For each task, decide what you need to recover, such as a command and its option. Avoid looking up the answer during preparation.
3. Pick one time limit for every attempt, for example two minutes. Use a separate timer for the limit. Start each search with an empty query and the previous result closed. Use the assigned tool as you normally would, including TerryMok's exact phrase option.
4. With the project environment active, run `python -m terrymok.note_trial`. Follow the prompts in a separate console. Press Enter to start searching. Return to the console and press Enter as soon as you verify the answer in its source, give up, or reach your limit. Mark success only for a verified answer.

Each tool gets one task from each pair. The first tool is chosen at random and the order reverses in the second pair. For two participants you can alternate the starting tool with `--first usual` and `--first terrymok`. Each person searches for a given answer only once.

The console shows completion counts, time for each attempt (including misses), and median time for successful attempts. Read completion counts first. Then compare the times within each pair where both tasks succeeded. With only one attempt per tool and cue, a difference may reflect the tasks or familiarity with the app. A participant who finds one easy answer and misses the other can have the lowest median.

To keep a local result, add `--output trial.json` with a fresh filename in an existing directory outside the repository. The timer records only task number, cue type, assigned tool, outcome and elapsed seconds. It never opens the notes. If you also want to study repeat use, ask a separate question a week later: did the participant choose TerryMok for another real search? Record a missing reply separately from a “no”.

[Open TerryMok](note-search.md) · [See the fixed-query benchmark](note-search-benchmark.md)
