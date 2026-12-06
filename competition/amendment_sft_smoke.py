import itertools
import json
import sys

from amendment_pilot import CELLS, compile_patch


def examples():
    instruction = (
        "Apply the library loan-limit amendments in order, as of now, to the initial table. "
        "Original means the initial table; a copy takes the source value when it is executed. "
        "Return only a JSON object of changed keys and final integer values. Omit unchanged keys."
    )
    for shift, direction, day_type in itertools.product(range(8), ("north", "south"), ("weekday", "weekend")):
        other = "south" if direction == "north" else "north"
        baseline = tuple(shift + value for value in (3, 5, 7, 9))
        initial = dict(zip(CELLS, baseline, strict=True))
        key = f"{direction}_{day_type}"
        source = f"{other}_{day_type}"
        for copy_first in (True, False):
            add = f"Increase {other} {day_type} limits by 2."
            copy = f"Copy the {other} {day_type} limit into the {direction} {day_type} limit."
            clauses = (copy, add) if copy_first else (add, copy)
            add_step = {"op": "add", "target": source, "value": 2}
            copy_step = {"op": "copy", "target": key, "value": source}
            steps = [copy_step, add_step] if copy_first else [add_step, copy_step]
            expected = {source: initial[source] + 2, key: initial[source] + (0 if copy_first else 2)}
            if compile_patch(steps, baseline) != expected:
                raise RuntimeError("Executor disagrees with the independent final-value calculation")
            yield {
                "messages": [
                    {"role": "system", "content": instruction},
                    {
                        "role": "user",
                        "content": f"Initial table: {json.dumps(initial)}\nAmendment: {' Then '.join(clauses)}",
                    },
                    {"role": "assistant", "content": json.dumps(expected, sort_keys=True)},
                ]
            }


def main():
    rows = list(examples())
    prompts = {row["messages"][1]["content"] for row in rows}
    if len(prompts) != len(rows):
        raise RuntimeError("Duplicate training prompt")
    for row in rows:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
