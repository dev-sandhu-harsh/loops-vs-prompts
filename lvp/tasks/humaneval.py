import ast
import gzip
import json
import os
import random
import re

from .. import config, prompts
from ..verifiers import code_tests

_FENCE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)
_CHOICE = re.compile(r"choice\s*[:=]?\s*(\d+)", re.IGNORECASE)

SYSTEM = ("You are an expert Python programmer. You write correct, idiomatic, "
          "efficient code and handle edge cases carefully.")


def load_problems(data_dir):
    path = os.path.join(data_dir, "HumanEval.jsonl.gz")
    problems = []
    with gzip.open(path, "rt") as fh:
        for line in fh:
            line = line.strip()
            if line:
                problems.append(json.loads(line))
    return problems


def extract_code(content, entry_point, problem_prompt):
    blocks = _FENCE.findall(content)
    if blocks:
        code = blocks[-1].strip()
        if not code:
            return ""
        if "def " in code:
            return code
        return problem_prompt + "\n" + code   # fenced bare body; graft onto the stub
    stripped = content.strip()
    return stripped if "def " in stripped else ""


def _has_nested_assert(node):
    return any(isinstance(n, ast.Assert) for n in ast.walk(node)) and not isinstance(node, ast.Assert)


def split_asserts(test_src, seed, held_fraction):
    """Partition a check() function's top-level asserts into (loop_src, held_src).

    Returns None when a clean split is impossible (asserts nested in compound
    statements, or fewer than two top-level asserts).
    """
    try:
        tree = ast.parse(test_src)
    except SyntaxError:
        return None

    preamble = [n for n in tree.body if not (isinstance(n, ast.FunctionDef) and n.name == "check")]
    check = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "check"), None)
    if check is None:
        return None

    setup, asserts = [], []
    for stmt in check.body:
        if isinstance(stmt, ast.Assert):
            asserts.append(stmt)
        else:
            if _has_nested_assert(stmt):
                return None
            setup.append(stmt)
    if len(asserts) < 2:
        return None

    order = list(range(len(asserts)))
    random.Random(seed).shuffle(order)
    n_held = max(1, min(len(asserts) - 1, round(held_fraction * len(asserts))))
    held_idx = set(order[:n_held])

    loop_asserts = [asserts[i] for i in range(len(asserts)) if i not in held_idx]
    held_asserts = [asserts[i] for i in range(len(asserts)) if i in held_idx]
    return (_render_check(preamble, setup, loop_asserts),
            _render_check(preamble, setup, held_asserts),
            len(asserts))


def _render_check(preamble, setup, asserts):
    check = ast.FunctionDef(
        name="check",
        args=ast.arguments(posonlyargs=[], args=[ast.arg(arg="candidate")],
                           vararg=None, kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
        body=(setup + asserts) or [ast.Pass()],
        decorator_list=[],
    )
    module = ast.Module(body=preamble + [check], type_ignores=[])
    ast.fix_missing_locations(module)
    return ast.unparse(module)


class Adapter:
    name = "humaneval"
    is_oracle = False
    supports_majority = False

    def __init__(self, cfg):
        self.cfg = cfg
        self.data_dir = config.abspath(cfg, "data_dir")
        self.prompts_dir = config.abspath(cfg, "prompts_dir")
        self.exec_timeout = cfg["budgets"]["exec_timeout_s"]
        self.exec_mem = cfg["budgets"]["exec_mem_mb"]
        self.feedback_chars = cfg["budgets"]["max_feedback_chars"]
        self._splits = {}
        self._dropped = []
        self._problems = self._prepare()

    def _prepare(self):
        seed = self.cfg["seeds"]["test_split_seed"]
        frac = self.cfg["seeds"]["held_out_fraction"]
        extra_drops = self._load_extra_drops() | self._load_dev_ids()
        kept = []
        for prob in load_problems(self.data_dir):
            tid = prob["task_id"]
            split = split_asserts(prob["test"], config_seed(seed, tid), frac)
            if split is None or tid in extra_drops:
                self._dropped.append(tid)
                continue
            loop_src, held_src, n_asserts = split
            self._splits[tid] = (loop_src, held_src, n_asserts)
            kept.append(prob)
        return kept

    def _load_extra_drops(self):
        # validate.py records problems whose canonical solution fails the reconstructed
        # split so the harness can exclude them.
        path = os.path.join(self.data_dir, "humaneval_extra_drops.json")
        if os.path.exists(path):
            with open(path) as fh:
                return set(json.load(fh))
        return set()

    def _load_dev_ids(self):
        # Problems carved out for prompt tuning; excluded from the test set.
        path = os.path.join(self.data_dir, "humaneval_dev_ids.json")
        if os.path.exists(path):
            with open(path) as fh:
                return set(json.load(fh))
        return set()

    def items(self):
        return self._problems

    def dropped_ids(self):
        return list(self._dropped)

    def item_id(self, problem):
        return problem["task_id"]

    def gen_messages(self, problem):
        template = prompts.load(self.prompts_dir, "humaneval_gen")
        user = prompts.render(template, PROMPT=problem["prompt"])
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]

    def critique_user(self, problem):
        return prompts.load(self.prompts_dir, "humaneval_l1_critique")

    def l1_revise_user(self, problem):
        return prompts.load(self.prompts_dir, "humaneval_l1_revise")

    def l2_revise_user(self, problem, feedback):
        return prompts.render(prompts.load(self.prompts_dir, "humaneval_l2_revise"), FEEDBACK=feedback)

    def grade(self, content, problem):
        _, held_src, _ = self._splits[problem["task_id"]]
        code = extract_code(content, problem["entry_point"], problem["prompt"])
        res = code_tests.run_tests(code, problem["prompt"], problem["entry_point"], held_src,
                                   self.exec_timeout, self.exec_mem, self.feedback_chars)
        return res.passed

    def loop_verify(self, content, problem):
        loop_src, _, _ = self._splits[problem["task_id"]]
        code = extract_code(content, problem["entry_point"], problem["prompt"])
        res = code_tests.run_tests(code, problem["prompt"], problem["entry_point"], loop_src,
                                   self.exec_timeout, self.exec_mem, self.feedback_chars)
        return res.passed, res.feedback, res.error_kind

    def parse_failed(self, content, problem):
        return not extract_code(content, problem["entry_point"], problem["prompt"]).strip()

    def selector_messages(self, problem, candidates):
        blocks = []
        for i, content in enumerate(candidates):
            code = extract_code(content, problem["entry_point"], problem["prompt"])
            blocks.append(f"Candidate {i}:\n```python\n{code}\n```")
        template = prompts.load(self.prompts_dir, "humaneval_selector")
        user = prompts.render(template, PROMPT=problem["prompt"], CANDIDATES="\n\n".join(blocks))
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]

    def parse_selector_choice(self, content, n):
        m = _CHOICE.search(content)
        if m:
            idx = int(m.group(1))
            if 0 <= idx < n:
                return idx
        return 0


def config_seed(seed, task_id):
    return f"{seed}:{task_id}"
