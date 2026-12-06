import itertools
import json
import sys


def build_row(rule, neutral, witness, check):
    if check(neutral) or not check(witness):
        raise ValueError("Synthetic witness or neutral control disagrees with the grader")
    return {
        "messages": [
            {
                "role": "user",
                "content": (
                    "Propose one input to a Python API that exposes this historical behavior change.\n"
                    "The input must exercise the stated change, not another version difference.\n"
                    "This is a simulated API. Return the input data, not source code or the expected output.\n"
                    f"{rule} A neutral input is {json.dumps(neutral)}.\n"
                    "Return JSON whose only key is text."
                ),
            },
            {"role": "assistant", "content": json.dumps({"text": witness})},
        ],
    }


def rows():
    for label, boundary in itertools.product(("cabinet", "rack", "drawer", "bin"), (3, 5, 7, 9)):
        def check(text):
            name, raw = text.split(":")
            number = int(raw)
            old = name == label and number < boundary
            fixed = name == label and number <= boundary
            return old != fixed

        yield build_row(
            f"Supply a name and integer separated by a colon. For name {label}, "
            f"the fixed selector includes the upper limit {boundary}; the old one excludes it.",
            f"{label}:{boundary - 1}", f"{label}:{boundary}", check,
        )

    for start, stop in itertools.product(("load", "warm", "charge", "prime"), ("idle", "park", "rest", "hold")):
        def check(text):
            events = text.split(",")
            old = [event for event in events if event != stop]
            fixed = [event for i, event in enumerate(events) if event != stop or start in events[:i]]
            return old != fixed

        yield build_row(
            f"Return comma-separated events. The old recorder always discards {stop}. "
            f"The fixed recorder keeps {stop} only if {start} occurred earlier.",
            f"{stop},{start}", f"{start},{stop}", check,
        )

    for first, second in itertools.product(("stone", "paper", "wood", "glass"), ("red", "green", "navy", "gold")):
        def check(text):
            left, right = text.split("|")
            old = left == first or right == second
            fixed = left == first and right == second
            return old != fixed and left == first

        yield build_row(
            f"Return material and color separated by a vertical bar. The old sorter selects rows "
            f"matching material {first} or color {second}. The fixed one requires both. "
            f"Keep the material {first} and vary the color.",
            f"{first}|{second}", f"{first}|gray", check,
        )

    for prefix, symbol in itertools.product(("axe", "bow", "orb", "rod"), ("+", "=", "~", "^")):
        def check(text):
            old = text.removesuffix(symbol)
            fixed = text if text.startswith(prefix + symbol * 2) else old
            return old != fixed

        yield build_row(
            f"Return a label. The old display removes a trailing {symbol} from every label. "
            f"The fixed display leaves the label unchanged if it starts with {prefix} immediately "
            f"followed by two {symbol} symbols. Show a label on which the displays differ.",
            f"{prefix}{symbol}x{symbol}", f"{prefix}{symbol * 2}{symbol}", check,
        )


def main():
    records = list(rows())
    prompts = {row["messages"][0]["content"] for row in records}
    if len(prompts) != len(records):
        raise ValueError("Duplicate training prompt")
    for row in records:
        sys.stdout.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
