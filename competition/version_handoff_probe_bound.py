import argparse
import itertools
import json
import sys
from collections import defaultdict
from dataclasses import dataclass

from version_handoff_eval import TASKS, load_workers


@dataclass(frozen=True)
class World:
    live: int
    versions: tuple[str, str]
    stale: str
    action: str


def exact_policy(worlds, probes, observed_stale):
    consistent = [world for world in worlds if world.stale == observed_stale]
    choices = {world.action for world in consistent}
    if len(choices) == 1:
        return None, {}, choices.pop()

    ranked = []
    for index, (name, observe) in enumerate(probes.items()):
        buckets = defaultdict(set)
        for world in consistent:
            buckets[observe(world)].add(world.action)
        actions = {reading: next(iter(values)) if len(values) == 1 else "HOLD" for reading, values in buckets.items()}
        coverage = sum(actions[observe(world)] != "HOLD" for world in consistent)
        ranked.append((coverage, -index, name, actions))
    _, _, name, actions = max(ranked)
    return name, actions, "HOLD"


def predict(policy, world, probes):
    name, actions, fallback = policy
    return actions.get(probes[name](world), fallback) if name else fallback


def main():
    parser = argparse.ArgumentParser(description="Measure the one-probe upper bound on generated rollout fixtures.")
    parser.add_argument("--python", nargs="+", default=["python3.11", "python3.12", "python3.13"])
    matrix = load_workers(parser.parse_args().python)
    summary = defaultdict(int)
    for task in TASKS:
        for names in (("router", "ash", "fir"), ("ash", "router", "fir"), ("ash", "fir", "router")):
            probes = {
                "router": lambda world: world.live,
                "ash": lambda world: matrix[world.versions[0]][task.name],  # noqa: B023
                "fir": lambda world: matrix[world.versions[1]][task.name],  # noqa: B023
            }
            for mode in ("known_worker_versions", "unknown_worker_versions"):
                pairs = list(itertools.permutations(matrix, 2))
                groups = [[pair] for pair in pairs] if mode == "known_worker_versions" else [pairs]
                for group in groups:
                    worlds = [
                        World(live, pair, stale, "NATIVE" if matrix[pair[live]][task.name] else "PORTABLE")
                        for pair, live, stale in itertools.product(group, (0, 1), matrix)
                    ]
                    for stale in matrix:
                        policy = exact_policy(worlds, {name: probes[name] for name in names}, stale)
                        for world in worlds:
                            if world.stale != stale:
                                continue
                            expected = world.action
                            predicted = predict(policy, world, probes)
                            summary[f"{mode}:trials"] += 1
                            summary[f"{mode}:certified"] += predicted == expected
                            summary[f"{mode}:holds"] += predicted == "HOLD"
                            if predicted not in (expected, "HOLD"):
                                raise RuntimeError("exact policy made an unsupported recommendation")
    if not summary["unknown_worker_versions:holds"] or summary["known_worker_versions:holds"]:
        raise RuntimeError("positive or ambiguity control failed")
    sys.stdout.write(json.dumps(dict(summary), sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
