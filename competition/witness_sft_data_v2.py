import itertools
import json
import sys

from witness_sft_data import build_row, rows as original_rows


def additional_rows():
    for key, value in itertools.product(("region", "codec", "theme", "units"), ("wide", "short", "soft", "hard")):
        def check(text):
            items = [tuple(item.split("=")) for item in text.split(",")]
            values = [item_value for item_key, item_value in items if item_key == key]
            return len(values) >= 2 and values[0] != value and values[-1] == value

        yield build_row(
            f"Return comma-separated key=value assignments. The old reader kept the first assignment "
            f"to {key}; the fixed reader keeps the last. Make the fixed value {value} and the old value different.",
            f"{key}={value}", f"{key}=default,{key}={value}", check,
        )

    for label, rank in itertools.product(("mint", "peach", "plum", "tan"), (2, 4, 6, 8)):
        def check(text):
            entries = [(int(raw), name) for name, raw in (item.split(":") for item in text.split(","))]
            if len(entries) != 2 or any(score != rank for score, _ in entries):
                return False
            old = sorted(entries)[0][1]
            fixed = min(entries, key=lambda entry: entry[0])[1]
            return old != label and fixed == label

        yield build_row(
            f"Return two comma-separated name:rank entries, both at rank {rank}. "
            f"The old picker breaks ties alphabetically. The fixed picker takes the entry listed first. "
            f"Make the fixed picker return {label} and the old picker return another name.",
            f"amber:{rank},{label}:{rank}", f"{label}:{rank},amber:{rank}", check,
        )

    for char, count in itertools.product(("m", "p", "s", "v"), (2, 3, 4, 5)):
        def check(text):
            occurrences = text.count(char)
            old = text.replace(char, "x", 1)
            fixed = text.replace(char, "x", count)
            return occurrences == count and old != fixed and fixed == "x" * count

        yield build_row(
            f"Return a literal string. The old replacer changes only the first {char} to x. "
            f"The fixed replacer changes up to {count} occurrences. Make the fixed output "
            f"exactly {count} x characters and make the old output different.",
            char, char * count, check,
        )

    for marker, gap in itertools.product(("fog", "dew", "rain", "snow"), (1, 2, 3, 4)):
        def check(text):
            tokens = text.split(",")
            positions = [i for i, token in enumerate(tokens) if token == marker]
            if len(positions) != 2:
                return False
            distance = positions[1] - positions[0] - 1
            old = distance > gap
            fixed = distance >= gap
            return not old and fixed

        yield build_row(
            f"Return comma-separated observations containing {marker} exactly twice. "
            f"The old detector requires more than {gap} intervening observations between them. "
            f"The fixed detector also accepts exactly {gap}. Make only the fixed detector accept.",
            f"{marker},{marker}", ",".join([marker] + ["clear"] * gap + [marker]), check,
        )


def main():
    records = [*original_rows(), *additional_rows()]
    if len({record["messages"][0]["content"] for record in records}) != len(records):
        raise ValueError("Duplicate training prompt")
    for record in records:
        sys.stdout.write(json.dumps(record) + "\n")


if __name__ == "__main__":
    main()
