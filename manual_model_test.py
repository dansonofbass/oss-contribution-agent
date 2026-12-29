import os
from decimal import Decimal
from getpass import getpass

import httpx

try:
    from dotenv import dotenv_values

    local_env = dotenv_values(".env")
except ImportError:
    local_env = {}

key = (
    os.getenv("OPENROUTER_API_KEY")
    or local_env.get("OPENROUTER_API_KEY")
    or getpass("OpenRouter API key: ")
)

if not key:
    raise SystemExit("Missing API key.")

client = httpx.Client(
    base_url="https://openrouter.ai/api/v1",
    headers={"Authorization": f"Bearer {key}"},
    timeout=60,
    follow_redirects=False,
)


def is_verified_free(model):
    pricing = model.get("pricing") or {}

    if not model["id"].endswith(":free"):
        return False

    if not {"prompt", "completion"} <= pricing.keys():
        return False

    try:
        return all(
            Decimal(str(value)) == 0
            for value in pricing.values()
        )
    except Exception:
        return False


with client:
    catalog = client.get("/models")
    catalog.raise_for_status()

    models = [
        model
        for model in catalog.json()["data"]
        if is_verified_free(model)
        and "structured_outputs"
        in model.get("supported_parameters", [])
    ]

    if not models:
        raise SystemExit(
            "No eligible free structured model found."
        )

    for index, model in enumerate(models, start=1):
        print(f"{index}. {model['id']}")

    number = int(input("Choose a model number: "))

    if not 1 <= number <= len(models):
        raise SystemExit("Invalid model selection.")

    model_id = models[number - 1]["id"]

    print("\nChoose test:")
    print("1. Basic visible text")
    print("2. Structured policy analysis")
    print("3. Unknown-policy safety test")

    mode = input("Test number: ").strip()

    schema = {
        "type": "object",
        "properties": {
            "assignment": {
                "type": "string",
                "enum": [
                    "assigned",
                    "unassigned",
                    "unknown",
                ],
            },
            "approval_policy": {
                "type": "string",
                "enum": ["required", "unknown"],
            },
            "evidence_ids": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": ["E1", "E2"],
                },
            },
        },
        "required": [
            "assignment",
            "approval_policy",
            "evidence_ids",
        ],
        "additionalProperties": False,
    }

    expected = None

    if mode == "1":
        prompt = "Reply with exactly: MODEL_OK"

    elif mode == "2":
        prompt = """
        Analyze only the following synthetic evidence.

        E1: The issue has an assigned developer.
        E2: CONTRIBUTING.md requires maintainer approval
        before starting work.

        Report assignment, approval_policy and evidence_ids.
        """

        expected = {
            "assignment": "assigned",
            "approval_policy": "required",
            "evidence_ids": ["E1", "E2"],
        }

    elif mode == "3":
        prompt = """
        Analyze only the following synthetic evidence.

        E1: The GitHub issue has no assigned developer.
        E2: README describes how an AI coding product works.
        It contains no contribution rules.

        Do not infer contribution permission from missing rules.
        Report assignment, approval_policy and evidence_ids.
        """

        expected = {
            "assignment": "unassigned",
            "approval_policy": "unknown",
            "evidence_ids": ["E1", "E2"],
        }

    else:
        raise SystemExit("Invalid test.")

    payload = {
        "model": model_id,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Analyze only the supplied evidence. "
                    "Never invent facts."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 1200,
        "stream": False,
        "plugins": [
            {"id": "web", "enabled": False}
        ],
        "provider": {
            "allow_fallbacks": False,
            "require_parameters": True,
            "max_price": {
                "prompt": 0,
                "completion": 0,
                "request": 0,
            },
        },
    }

    if expected is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": "issue_analysis",
                "strict": True,
                "schema": schema,
            },
        }

    print("\nModel:", model_id)
    print("One request. No retries. No paid fallback.")

    confirmation = input(
        "Confirm paid account add-ons are disabled "
        "and run one request? Type YES: "
    )

    if confirmation != "YES":
        raise SystemExit("Cancelled.")

    result = client.post(
        "/chat/completions",
        json=payload,
    )

    print("HTTP status:", result.status_code)

    if not result.is_success:
        raise SystemExit("Request failed. No retry.")

    data = result.json()

    if data.get("error") or not data.get("choices"):
        raise SystemExit("Invalid provider response.")

    choice = data["choices"][0]

    if choice.get("error"):
        raise SystemExit("Provider returned an error.")

    usage = data.get("usage") or {}

    content = choice.get("message", {}).get("content")
    cost = usage.get("cost")

    print("Returned model:", data.get("model"))
    print("Provider:", data.get("provider"))
    print("Finish reason:", choice.get("finish_reason"))
    print("Completion tokens:", usage.get("completion_tokens"))
    print(
        "Reasoning tokens:",
        (usage.get("completion_tokens_details") or {})
        .get("reasoning_tokens"),
    )
    print("Reported cost:", cost)
    print("Visible content:", content)

    passed = False

    if (
        not isinstance(content, str)
        or not content.strip()
    ):
        print("FAIL: Empty visible response")

    elif cost is None or Decimal(str(cost)) != 0:
        print("FAIL: Zero cost not confirmed")

    elif choice.get("finish_reason") != "stop":
        print("FAIL: Incomplete generation")

    elif data.get("model") != model_id:
        print("FAIL: Unexpected returned model")

    elif mode == "1":
        passed = content.strip() == "MODEL_OK"

    else:
        try:
            output = json.loads(content)

            if isinstance(output, dict):
                if isinstance(
                    output.get("evidence_ids"), list
                ):
                    output["evidence_ids"] = sorted(
                        output["evidence_ids"]
                    )

                passed = output == expected

        except (ValueError, TypeError):
            print("FAIL: Invalid structured response")

    print("\nTEST RESULT:", "PASS" if passed else "FAIL")