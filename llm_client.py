import os
import json
import anthropic

# ── Schema keys must exactly match the prompt's OUTPUT SCHEMA ──────────────
REQUIRED_KEYS = [
    "property_issue_summary",
    "area_wise_observations",
    "probable_root_cause",
    "severity_assessment",
    "recommended_actions",
    "additional_notes",
    "missing_or_unclear_information",
]

AREA_REQUIRED_KEYS = ["area", "observation", "severity", "thermal_image_reference"]


def load_prompt() -> str:
    """Loads the system prompt from prompts/ddr_prompt.txt (sibling of this file)."""
    prompt_path = os.path.join(os.path.dirname(__file__), "prompts", "ddr_prompt.txt")
    with open(prompt_path, "r") as f:
        return f.read()


def _clean_json_response(raw: str) -> str:
    """
    Strips markdown code fences that models sometimes add despite instructions.
    Handles:  ```json ... ```  and  ``` ... ```
    """
    raw = raw.strip()
    if raw.startswith("```"):
        # Remove the opening fence (```json or ```)
        first_newline = raw.find("\n")
        if first_newline != -1:
            raw = raw[first_newline + 1:]
        # Remove the closing fence
        if raw.endswith("```"):
            raw = raw[:-3]
    return raw.strip()


def generate_ddr_json(
    api_key: str,
    inspection_images: list,
    thermal_images: list,
) -> dict | None:
    """
    Sends the processed PDF page blocks to Claude for multimodal fusion.

    The content block order is:
        [label + image for each inspection page]
        [label + image for each thermal page]
        [final instruction]

    Returns a parsed dict on success, None on failure.
    """
    if not api_key:
        raise ValueError("Anthropic API key is missing.")

    client = anthropic.Anthropic(api_key=api_key)
    system_prompt = load_prompt()

    content_block = []
    content_block.append({"type": "text", "text": "--- INSPECTION REPORT ---"})
    content_block.extend(inspection_images)
    content_block.append({"type": "text", "text": "--- THERMAL REPORT ---"})
    content_block.extend(thermal_images)
    content_block.append({
        "type": "text",
        "text": (
            "You have now reviewed all pages of both documents. "
            "Generate the DDR JSON exactly as instructed. "
            "Output ONLY the raw JSON object — no markdown, no explanation."
        ),
    })

    raw_output = ""
    try:
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=8192,
            temperature=0.2,
            system=system_prompt,
            messages=[{"role": "user", "content": content_block}],
        )

        raw_output = response.content[0].text
        cleaned = _clean_json_response(raw_output)
        return json.loads(cleaned)

    except json.JSONDecodeError:
        print("[ERROR] [llm_client] Model returned non-JSON output.")
        print("Raw output was:\n", raw_output)
        return None
    except anthropic.APIStatusError as e:
        print(f"[ERROR] [llm_client] Anthropic API error {e.status_code}: {e.message}")
        return None
    except Exception as e:
        print(f"[ERROR] [llm_client] Unexpected error: {e}")
        return None


def validate_ddr_schema(ddr_data: dict) -> bool:
    """
    Validates that the LLM response contains all required top-level keys
    and that each area observation contains all required sub-keys.

    Keys use snake_case to match the prompt's OUTPUT SCHEMA.
    """
    if not ddr_data or not isinstance(ddr_data, dict):
        print("[ERROR] [validate] DDR data is empty or not a dict.")
        return False

    for key in REQUIRED_KEYS:
        if key not in ddr_data:
            print(f"[ERROR] [validate] Missing required top-level key: '{key}'")
            return False

    observations = ddr_data.get("area_wise_observations", [])
    if not isinstance(observations, list) or len(observations) == 0:
        print("[ERROR] [validate] 'area_wise_observations' must be a non-empty list.")
        return False

    for i, obs in enumerate(observations):
        for sub_key in AREA_REQUIRED_KEYS:
            if sub_key not in obs:
                print(f"[ERROR] [validate] Observation #{i + 1} is missing key: '{sub_key}'")
                return False

    actions = ddr_data.get("recommended_actions", [])
    if not isinstance(actions, list) or len(actions) == 0:
        print("[ERROR] [validate] 'recommended_actions' must be a non-empty list.")
        return False

    return True