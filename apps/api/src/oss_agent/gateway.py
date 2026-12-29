from oss_agent.domain import Generation, ProviderConnection
from oss_agent.errors import AdapterError


async def summarize(
    provider: ProviderConnection, model: str, evidence: dict[str, str]
) -> Generation:
    import json

    result = await provider.generate(model, json.dumps(evidence))
    if not set(result.evidence_ids).issubset(evidence):
        raise AdapterError("fabricated_evidence_id")
    return result
