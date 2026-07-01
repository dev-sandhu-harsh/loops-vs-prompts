import json
import random

from .. import config, prompts
from ..verifiers import schema_validator

SYSTEM = "You extract structured data from documents and return strict JSON."

NAMES = ["Acme Corp", "Globex LLC", "Initech", "Umbrella Inc", "Hooli", "Stark Industries",
         "Wayne Enterprises", "Wonka Co", "Soylent Ltd", "Cyberdyne Systems"]
CURRENCIES = [("USD", "$"), ("EUR", "€"), ("GBP", "£")]

SCHEMA = {
    "type": "object",
    "properties": {
        "invoice_id": {"type": "string"},
        "date": {"type": "string"},
        "customer_name": {"type": "string"},
        "amount_due": {"type": "number"},
        "currency": {"type": "string", "enum": ["USD", "EUR", "GBP"]},
        "paid": {"type": "boolean"},
    },
    "required": ["invoice_id", "date", "customer_name", "amount_due", "currency", "paid"],
    "additionalProperties": False,
}


def generate(n, seed):
    rng = random.Random(seed)
    items = []
    for i in range(n):
        code, symbol = rng.choice(CURRENCIES)
        gold = {
            "invoice_id": f"INV-{rng.randint(10000, 99999)}",
            "date": f"{rng.randint(2023, 2025)}-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}",
            "customer_name": rng.choice(NAMES),
            "amount_due": round(rng.uniform(50, 9999), 2),
            "currency": code,
            "paid": rng.choice([True, False]),
        }
        document = (
            "INVOICE\n"
            f"Invoice Number: {gold['invoice_id']}\n"
            f"Date: {gold['date']}\n"
            f"Bill To: {gold['customer_name']}\n"
            f"Amount Due: {symbol}{gold['amount_due']:.2f}\n"
            f"Status: {'Paid' if gold['paid'] else 'Unpaid'}\n"
        )
        items.append({"task_id": f"extraction/{i}", "document": document, "gold": gold,
                      "schema": SCHEMA})
    return items


def _normalize(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    return value


def records_match(pred, gold):
    if not isinstance(pred, dict):
        return False
    for key, gold_value in gold.items():
        if key not in pred or _normalize(pred[key]) != _normalize(gold_value):
            return False
    return True


class Adapter:
    name = "extraction"
    is_oracle = False
    supports_majority = True

    def __init__(self, cfg):
        self.cfg = cfg
        self.prompts_dir = config.abspath(cfg, "prompts_dir")
        spec = cfg["tasks"]["extraction"]
        self._problems = generate(spec["test_size"], spec["gen_seed"])

    def items(self):
        return self._problems

    def dropped_ids(self):
        return []

    def item_id(self, problem):
        return problem["task_id"]

    def gen_messages(self, problem):
        template = prompts.load(self.prompts_dir, "extraction_gen")
        user = prompts.render(template, SCHEMA=json.dumps(problem["schema"], indent=2),
                              DOCUMENT=problem["document"])
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]

    def critique_user(self, problem):
        return prompts.load(self.prompts_dir, "extraction_l1_critique")

    def l1_revise_user(self, problem):
        return prompts.load(self.prompts_dir, "extraction_l1_revise")

    def l2_revise_user(self, problem, feedback):
        return prompts.render(prompts.load(self.prompts_dir, "extraction_l2_revise"), FEEDBACK=feedback)

    def grade(self, content, problem):
        _, obj = schema_validator.validate(content, problem["schema"])
        return records_match(obj, problem["gold"])

    def loop_verify(self, content, problem):
        result, _ = schema_validator.validate(content, problem["schema"])
        return result.valid, result.feedback, ("pass" if result.valid else "schema")

    def parse_failed(self, content, problem):
        return schema_validator.extract_json(content) is None

    def majority_key(self, content, problem):
        obj = schema_validator.extract_json(content)
        if obj is None:
            return None
        return json.dumps(obj, sort_keys=True)
