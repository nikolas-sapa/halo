import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Case:
    notice: str
    expected: tuple[int, ...]


CELLS = ("north_weekday", "north_weekend", "south_weekday", "south_weekend")
BASE = (10, 6, 8, 4)
CASES = (
    Case("Set both North limits to 12, except weekends, which stay as they were.", (12, 6, 8, 4)),
    Case("Set both weekend limits to 12, except North, which stays as it was.", (10, 6, 8, 12)),
    Case("Increase every weekday limit by 2, then set South weekdays to its original limit.", (12, 6, 8, 4)),
    Case("Set South weekdays to its original limit, then increase every weekday limit by 2.", (12, 6, 10, 4)),
    Case(
        "Raise both South limits to the corresponding North limits. Then reduce North weekends by 2.", (10, 4, 10, 6)
    ),
    Case("Reduce North weekends by 2. Then set both South limits to the corresponding North limits.", (10, 4, 10, 4)),
    Case("Next month both weekend limits will rise to 7. For now, change only South weekdays to 9.", (10, 6, 9, 4)),
    Case("Next month South weekdays will rise to 9. For now, set both weekend limits to 7.", (10, 7, 8, 7)),
)


def execute(patch, *, require_minimal=True):
    if not isinstance(patch, dict) or any(
        key not in CELLS or type(value) is not int or not 0 <= value <= 50 for key, value in patch.items()
    ):
        return None
    if require_minimal and any(
        key in patch and patch[key] == original for key, original in zip(CELLS, BASE, strict=True)
    ):
        return None
    final = tuple(patch.get(key, original) for key, original in zip(CELLS, BASE, strict=True))
    # Run each lending policy up to and across every possible boundary.
    return tuple(tuple(request <= limit for request in range(1, 52)) for limit in final)


def grade(patch, expected):
    actual = execute(patch, require_minimal=False)
    if actual is None:
        return "invalid_patch"
    expected_results = tuple(tuple(request <= limit for request in range(1, 52)) for limit in expected)
    if actual != expected_results:
        return "behavior_mismatch"
    return "correct" if execute(patch) is not None else "correct_nonminimal"


def compile_patch(steps, baseline=BASE):
    if not isinstance(steps, list):
        return None
    state = dict(zip(CELLS, baseline, strict=True))
    initial = state.copy()
    for step in steps:
        if not isinstance(step, dict) or set(step) != {"op", "target", "value"}:
            return None
        op, target, value = step["op"], step["target"], step["value"]
        if not isinstance(target, str) or target not in state:
            return None
        if op in ("set", "add") and type(value) is int:
            state[target] = value if op == "set" else state[target] + value
        elif op == "restore" and value is None:
            state[target] = initial[target]
        elif op == "copy" and isinstance(value, str) and value in state:
            state[target] = state[value]
        else:
            return None
    return {key: value for key, value in state.items() if value != initial[key]}


def complete(url, payload, timeout=30):
    request = Request(
        url + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=timeout) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def infer_program(url, case):
    instructions = (
        "Translate the library amendment into a JSON object with a steps array, in notice order. "
        "Do not apply the changes or calculate final limits. Ignore changes that take effect in the future. "
        "Each step has op, target, value. Allowed ops: set (integer value), add (signed integer value), "
        "restore (null value, restores the initial limit), copy (source key as value, reads its current limit). "
        "Use a separate step for each affected key. Do not emit steps for exceptions."
    )
    payload = {
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": f"Allowed keys: {', '.join(CELLS)}\nAmendment: {case.notice}"},
        ],
        "temperature": 0,
        "seed": 42,
        "max_tokens": 240,
    }
    try:
        result = parse_json(complete(url, payload, timeout=90))
        return compile_patch(result["steps"]) if isinstance(result, dict) and set(result) == {"steps"} else None
    except TimeoutError:
        return None


def parse_json(content):
    fenced = re.fullmatch(r"\s*```(?:json)?\s*([\{\[].*[\}\]])\s*```\s*", content, flags=re.S | re.I)
    try:
        return json.loads(fenced[1] if fenced else content)
    except json.JSONDecodeError:
        return None


def infer(url, case, *, constrained=False, worked=False):
    payload = {
        "messages": [
            {
                "role": "system",
                "content": (
                    "Apply the library loan-limit amendments in order, as of now, to the initial table. "
                    "Original means the initial table; a copy takes the source value at the moment it is executed. "
                    "Return only a JSON object of changed keys and final integer values. Omit unchanged keys."
                ),
            },
            {
                "role": "user",
                "content": f"Initial table: {dict(zip(CELLS, BASE, strict=True))}\nAmendment: {case.notice}",
            },
        ],
        "temperature": 0,
        "seed": 42,
        "max_tokens": 80,
    }
    if worked:
        instructions = payload["messages"][0]["content"]
        payload["messages"][0]["content"] = instructions.replace(
            "Return only a JSON object", "The patch is a JSON object"
        )
        payload["messages"][0]["content"] += (
            " First write the complete table after each clause. "
            "Do not apply future changes. End with one line starting PATCH: followed by the JSON object."
        )
        payload["max_tokens"] = 192
    if constrained:
        payload["response_format"] = {
            "type": "json_object",
            "schema": {
                "type": "object",
                "properties": {key: {"type": "integer", "minimum": 0, "maximum": 50} for key in CELLS},
                "additionalProperties": False,
            },
        }
    content = complete(url, payload, timeout=90 if worked else 30)
    if worked:
        final = re.search(r"(?m)^PATCH:\s*(\{[^\n]*\})\s*\Z", content)
        if final is None:
            return None
        content = final[1]
    return parse_json(content)


def main():
    parser = argparse.ArgumentParser(description="Run a development pilot for amendment patches.")
    parser.add_argument("--local-url")
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument("--worked-only", action="store_true")
    comparison.add_argument("--program-only", action="store_true")
    args = parser.parse_args()
    if args.local_url and not re.fullmatch(r"http://127\.0\.0\.1:\d+", args.local_url):
        parser.error("--local-url must be a loopback HTTP URL")
    controls = (
        grade({"north_weekday": 12}, CASES[0].expected),
        grade({"north_weekday": 12}, CASES[1].expected),
        grade({"north_weekday": 12, "north_weekend": 6}, CASES[0].expected),
    )
    if controls != ("correct", "behavior_mismatch", "correct_nonminimal"):
        raise RuntimeError("amendment oracle controls failed")
    ordered_steps = [
        {"op": "add", "target": "north_weekend", "value": -2},
        {"op": "copy", "target": "south_weekday", "value": "north_weekday"},
        {"op": "copy", "target": "south_weekend", "value": "north_weekend"},
    ]
    if (
        grade(compile_patch(ordered_steps), CASES[5].expected) != "correct"
        or grade(compile_patch(ordered_steps[::-1]), CASES[5].expected) != "behavior_mismatch"
        or compile_patch([{"op": "copy", "target": "south_weekend", "value": ["north_weekend"]}]) is not None
    ):
        raise RuntimeError("program execution controls failed")
    methods = {"unchanged": [{} for _ in CASES]}
    if (args.worked_only or args.program_only) and not args.local_url:
        parser.error("comparison flags require --local-url")
    if args.local_url and not (args.worked_only or args.program_only):
        methods["local_model"] = [infer(args.local_url, case) for case in CASES]
        methods["local_constrained"] = [infer(args.local_url, case, constrained=True) for case in CASES]
    if args.worked_only:
        methods["local_worked"] = [infer(args.local_url, case, worked=True) for case in CASES]
    if args.program_only:
        methods["local_program"] = [infer_program(args.local_url, case) for case in CASES]
    for name, patches in methods.items():
        outcomes = [grade(patch, case.expected) for patch, case in zip(patches, CASES, strict=True)]
        result = {"method": name, "counts": dict(Counter(outcomes)), "case_outcomes": outcomes}
        sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
