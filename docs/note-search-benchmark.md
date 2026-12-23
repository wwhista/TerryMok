# Finding a known passage in a technical notebook

On seven public TerryMok guides (103 passages), TerryMok placed the designated passage in the first three results for 14 of 16 answerable queries. Case-insensitive substring search found 5 and requiring every query term in any order found 7. Exact phrase lookup was much quicker to compute. The observed benefit was retrieving passages with imperfect wording.

| Query family | Tasks | Phrase, top 3 | All words, top 3 | TerryMok, top 3 |
| --- | ---: | ---: | ---: | ---: |
| Exact phrase or number | 4 | 4 | 3 | 4 |
| Keywords | 4 | 1 | 4 | 4 |
| Misspellings | 4 | 0 | 0 | 3 |
| Description from memory | 4 | 0 | 0 | 3 |

* For `NaN/Infinity`, both phrase search and TerryMok put the passage first. Phrase search showed one result and TerryMok showed five.
* For `SVD scaling vocabulary`, the all-words method and TerryMok both placed the passage first. For `cosnie similarty`, only TerryMok returned the intended passage, at rank one.
* For `previous answer after editing the question`, the relevant UI instructions appeared second in TerryMok. For `why do exclamation marks increase word count`, the expected passage about punctuation-only tokens was missing from all three top fives.
* On four additional absent topics, both literal methods returned an empty list four times. TerryMok returned an empty list once. On each of the other three it offered five irrelevant results, including for `reset printer ink counter`.

## Timing and interpretation

On Windows with Python 3.12.0, median warm query time was 0.0193 ms for a phrase, 0.155 ms for all words, and 4.4143 ms for TerryMok. Preparing the loaded passages took 7.55 ms for literal search and 116.90 ms for TerryMok including TF-IDF fitting. These measurements cover a single local process, with warm filesystem caches. They exclude app startup, typing, reading and reformulating queries. Time to a correct answer for a person is still unmeasured.

This small benchmark uses manually written queries, primarily in English, against public project documentation. Each answerable query has one designated source passage. Other useful answers could exist. The balanced family sizes are a test design choice and real usage frequencies may differ. The exact-number target for `5496` was corrected after the first run to point to the table containing that value. All methods were rerun with the corrected target.

## Reproduce

From the repository root with the project environment active, run `python scripts/benchmark_notes.py`. The script reads the named public files in fixed order, uses the application's passage splitter and compares the same five-result limit. The literal methods browse in source order using case-folded substrings. The all-words method splits the query on whitespace and requires every term. TerryMok uses its shipping ranking. Each query is warmed once and timed 25 times per method. Setup is timed once per index. The output lists each target file and starting line, rank within the first five (null for a miss) and number shown. [Measured results](note-search-benchmark.json)
