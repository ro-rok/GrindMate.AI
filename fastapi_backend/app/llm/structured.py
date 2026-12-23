"""
Model output that has to have a shape. The reply is parsed and validated; if it does not fit, the
model is asked once more, and after that the feature says it failed rather than showing junk.
"""
import json
import re

from pydantic import BaseModel, ValidationError

from ..core.errors import AppError
from . import service


def schema_of(model: type[BaseModel]) -> dict:
    """A strict JSON schema: every field required, nothing extra."""
    def strict(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"])
            for key in ("title", "default", "maxLength", "minLength", "maxItems", "minItems"):
                node.pop(key, None) if not isinstance(node.get(key), dict) else None
            for value in node.values():
                strict(value)
        elif isinstance(node, list):
            for value in node:
                strict(value)
        return node

    return strict(model.model_json_schema())


def parse(text: str, model: type[BaseModel]) -> BaseModel:
    text = text.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.S)
    if fenced:
        text = fenced.group(1)
    return model.model_validate(json.loads(text))


async def generate(db, user, *, system: str, content: str, model: type[BaseModel], purpose: str, check=None):
    """(validated object, meta). `check(obj)` may return why the object is still not acceptable."""
    schema = schema_of(model)
    system = f"{system}\nReply with one JSON object and nothing else, matching this JSON schema:\n{json.dumps(schema)}"
    messages = [{"role": "user", "content": content}]
    selection = service.resolve(user)
    for attempt in (1, 2):
        result, meta = await service.generate(db, user, system=system, messages=messages, purpose=purpose,
                                              schema=schema, selection=selection)
        try:
            obj = parse(result.text, model)
            problem = check(obj) if check else None
        except (ValueError, ValidationError, RecursionError):
            obj, problem = None, "it was not the JSON asked for"
        if not problem:
            return obj, meta
        messages += [{"role": "assistant", "content": result.text[:4000]},
                     {"role": "user", "content": f"That reply cannot be used: {problem}. Send a corrected JSON object."}]
    raise AppError(502, "The model did not give a usable answer. Try again.", code="bad_output")
