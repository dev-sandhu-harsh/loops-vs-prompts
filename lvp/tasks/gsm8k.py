import json
import os
import random

from .. import config, prompts
from ..verifiers import gsm8k_checker

SYSTEM = ("You are a careful problem solver. You reason step by step and double-check "
          "your arithmetic.")

INCORRECT_FEEDBACK = ("The submitted final answer is incorrect. Re-examine your reasoning "
                      "and try again.")


def load_split(data_dir, split):
    path = os.path.join(data_dir, f"gsm8k_{split}.jsonl")
    rows = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def gold_of(problem):
    return problem["answer"].split("####")[-1].strip()


class Adapter:
    name = "gsm8k"
    is_oracle = True            # the loop checker compares to the gold answer (upper bound)
    supports_majority = True

    def __init__(self, cfg):
        self.cfg = cfg
        self.data_dir = config.abspath(cfg, "data_dir")
        self.prompts_dir = config.abspath(cfg, "prompts_dir")
        self._problems = self._sample()

    def _sample(self):
        rows = load_split(self.data_dir, "test")
        for i, row in enumerate(rows):
            row["task_id"] = f"gsm8k/{i}"
        n = self.cfg["tasks"]["gsm8k"]["test_size"]
        if n == "all" or n >= len(rows):
            return rows
        seed = self.cfg["tasks"]["gsm8k"]["test_sample_seed"]
        return random.Random(seed).sample(rows, n)

    def items(self):
        return self._problems

    def dropped_ids(self):
        return []

    def item_id(self, problem):
        return problem["task_id"]

    def gen_messages(self, problem):
        template = prompts.load(self.prompts_dir, "gsm8k_gen")
        user = prompts.render(template, QUESTION=problem["question"])
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]

    def critique_user(self, problem):
        return prompts.load(self.prompts_dir, "gsm8k_l1_critique")

    def l1_revise_user(self, problem):
        return prompts.load(self.prompts_dir, "gsm8k_l1_revise")

    def l2_revise_user(self, problem, feedback):
        return prompts.render(prompts.load(self.prompts_dir, "gsm8k_l2_revise"), FEEDBACK=feedback)

    def grade(self, content, problem):
        return gsm8k_checker.check(content, gold_of(problem)).correct

    def loop_verify(self, content, problem):
        correct = gsm8k_checker.check(content, gold_of(problem)).correct
        if correct:
            return True, "", "pass"
        return False, INCORRECT_FEEDBACK, "incorrect"

    def parse_failed(self, content, problem):
        return gsm8k_checker.check(content, gold_of(problem)).parse_failed

    def majority_key(self, content, problem):
        res = gsm8k_checker.check(content, gold_of(problem))
        return None if res.parse_failed else res.parsed
