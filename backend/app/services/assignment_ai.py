import json
import logging
from typing import Dict, Tuple

import requests

from ..config import settings

logger = logging.getLogger(__name__)


def choose_representative_keys(assignment_data: dict) -> Tuple[Dict[str, str], str]:
    if not settings.OPENAI_API_KEY:
        return {}, "Rules-based"

    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.OPENAI_MODEL,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Select one eligible representative per lead. Prefer the closest area/locality, "
                            "then relevant specialization and segment experience. Balance workload and never "
                            "exceed capacity. Use only the supplied keys and eligible representatives. "
                            "Return JSON with an assignments array containing lead_key and rep_key."
                        ),
                    },
                    {"role": "user", "content": json.dumps(assignment_data)},
                ],
                "temperature": 0,
                "max_tokens": 400,
                "response_format": {"type": "json_object"},
            },
            timeout=12,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        result = json.loads(content)
    except requests.RequestException as exc:
        logger.warning("OpenAI assignment request failed; using local ranking: %s", exc)
        return {}, "Rules fallback"
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        logger.warning("OpenAI assignment response was invalid; using local ranking: %s", exc)
        return {}, "Rules fallback"

    if not isinstance(result, dict) or not isinstance(result.get("assignments"), list):
        logger.warning("OpenAI assignment response did not contain an assignments list; using local ranking.")
        return {}, "Rules fallback"

    eligible_by_lead = {
        row["lead_key"]: set(row.get("eligible_rep_keys", []))
        for row in assignment_data.get("leads", [])
        if isinstance(row, dict) and isinstance(row.get("lead_key"), str)
    }
    selected = {}
    invalid_rows = 0
    for row in result["assignments"]:
        if not isinstance(row, dict):
            invalid_rows += 1
            continue
        lead_key = row.get("lead_key")
        rep_key = row.get("rep_key")
        if (
            lead_key not in eligible_by_lead
            or rep_key not in eligible_by_lead[lead_key]
            or lead_key in selected
        ):
            invalid_rows += 1
            continue
        selected[lead_key] = rep_key

    if invalid_rows:
        logger.warning("Ignored %s invalid OpenAI assignment recommendation(s).", invalid_rows)
    if not selected:
        logger.warning("OpenAI returned no eligible assignment recommendations; using local ranking.")
        return {}, "Rules fallback"
    return selected, "OpenAI"
