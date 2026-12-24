"""Time a four-task comparison of TerryMok and the participant's usual search."""

import argparse
import json
import random
import time
from pathlib import Path
from statistics import median


METHODS = {"terrymok": "TerryMok", "usual": "ваш обычный поиск"}
TASKS = (("symptom", "по описанию"), ("literal", "по точной фразе или коду"))


def run_trial(first, *, ask, clock=time.perf_counter):
    second = "usual" if first == "terrymok" else "terrymok"
    attempts = []
    for number, method in enumerate((first, second, second, first), start=1):
        family, cue = TASKS[(number - 1) // 2]
        ask(f"Задача {number} ({cue}), инструмент: {METHODS[method]}. "
            "Прочитайте свою задачу. Enter, когда готовы начать: ")
        start = clock()
        ask("Ищите. Как только проверите ответ в заметке или прекратите поиск, нажмите Enter: ")
        elapsed = clock() - start
        outcome = ask("Нашли и проверили ответ? 1 = да, 0 = сдался или истекло время: ").strip()
        while outcome not in ("0", "1"):
            outcome = ask("Введите 1 или 0: ").strip()
        attempts.append({"task": number, "cue": family, "method": method,
                         "found": outcome == "1", "seconds": round(elapsed, 3)})
    return attempts


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first", choices=METHODS, help="first method (default: random)")
    parser.add_argument("--output", type=Path, help="save results to a new local JSON file")
    args = parser.parse_args(argv)
    if args.output and (args.output.exists() or not args.output.parent.is_dir()):
        parser.error("--output requires a new file in an existing directory")

    print("Откройте те же заметки в обоих инструментах. Подготовьте четыре разные задачи "
          "с известным критерием успеха. Для первых двух вы помните симптом, "
          "для последних двух точную фразу или код. Запишите задачи по порядку на бумаге. "
          "Заранее выберите одинаковый предел времени для каждой попытки. "
          "Сюда тексты задач и заметок вводить не нужно. Ctrl+C прерывает сессию.")
    try:
        if input("Готовы добровольно начать? Введите 1 для старта: ").strip() != "1":
            return 0
        attempts = run_trial(args.first or random.choice(tuple(METHODS)), ask=input)
    except (EOFError, KeyboardInterrupt):
        print("\nСессия прервана.")
        return 1

    for method, label in METHODS.items():
        rows = [row for row in attempts if row["method"] == method]
        times = [row["seconds"] for row in rows if row["found"]]
        typical = f"{median(times):.1f} с" if times else "нет успешных попыток"
        print(f"{label}: найдено {len(times)}/{len(rows)}, медиана успешных попыток: {typical}")
    for row in attempts:
        result = "найдено" if row["found"] else "поиск прекращён"
        print(f"#{row['task']} {METHODS[row['method']]}: {result}, {row['seconds']:.1f} с")
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8") as handle:
                json.dump({"attempts": attempts}, handle, indent=2)
                handle.write("\n")
        except OSError as exc:
            parser.exit(1, f"Could not save the trial: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
