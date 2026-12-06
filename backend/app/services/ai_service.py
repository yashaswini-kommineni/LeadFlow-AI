"""Gemini AI lead analysis service with strict validation and failure handling."""

from collections.abc import Callable
import json
import logging
from pathlib import Path

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from backend.app.core.config import Settings, settings as default_settings
from backend.app.schemas.ai import AIAnalysis

logger = logging.getLogger(__name__)

PROMPT_FILE_PATH = Path(__file__).resolve().parent.parent / "prompts" / "lead_analysis.txt"

LeadAnalyzerFn = Callable[[str, str, str], AIAnalysis]


class AIAnalysisError(Exception):
    """Sanitized exception raised when AI lead analysis fails or returns invalid data."""

    def __init__(self, user_message: str) -> None:
        super().__init__(user_message)
        self.user_message = user_message


def load_analysis_prompt(prompt_path: Path = PROMPT_FILE_PATH) -> str:
    """Load the version-controlled system prompt from disk."""
    try:
        content = prompt_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise AIAnalysisError("AI analysis failed: prompt template is unavailable.") from exc
    if not content:
        raise AIAnalysisError("AI analysis failed: prompt template is empty.")
    return content


def build_user_content(
    company_name: str,
    service_required: str,
    enquiry_description: str,
) -> str:
    """Build untrusted customer data payload without sending email or personal name."""
    return (
        "Analyse the following untrusted customer enquiry data:\n"
        f"- Company Name: {company_name}\n"
        f"- Customer Selected Service: {service_required}\n"
        "- Enquiry Description:\n"
        '"""\n'
        f"{enquiry_description}\n"
        '"""'
    )


def validate_ai_json(raw_text: str | None) -> AIAnalysis:
    """Parse and independently validate raw AI JSON output using Pydantic."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise AIAnalysisError("AI analysis failed: empty response from model.")

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise AIAnalysisError("AI analysis failed: malformed JSON response.") from exc

    try:
        return AIAnalysis.model_validate(parsed)
    except ValidationError as exc:
        raise AIAnalysisError(
            "AI analysis failed: response did not match the required schema."
        ) from exc


def _strip_additional_properties(obj: object) -> object:
    """Recursively remove additionalProperties from JSON schema for Gemini compatibility."""
    if isinstance(obj, dict):
        return {
            key: _strip_additional_properties(val)
            for key, val in obj.items()
            if key != "additionalProperties"
        }
    if isinstance(obj, list):
        return [_strip_additional_properties(item) for item in obj]
    return obj


def _gemini_response_schema() -> dict:
    """Build a Gemini-compatible JSON schema while keeping strict local Pydantic validation."""
    return _strip_additional_properties(AIAnalysis.model_json_schema())  # type: ignore[return-value]


def _check_response_completeness(response: object) -> None:
    """Reject blocked or incomplete Gemini responses before parsing text."""
    candidates = getattr(response, "candidates", None)
    if candidates is not None and len(candidates) == 0:
        raise AIAnalysisError("AI analysis failed: model returned no candidates.")

    if candidates:
        finish_reason = getattr(candidates[0], "finish_reason", None)
        if finish_reason is not None:
            reason_str = str(finish_reason).upper()
            if "STOP" not in reason_str:
                raise AIAnalysisError(
                    "AI analysis failed: model response was blocked or incomplete."
                )


def _map_api_error(exc: genai_errors.APIError) -> AIAnalysisError:
    """Map Google Gen AI SDK APIError status codes to sanitized messages."""
    code = getattr(exc, "code", None)
    if code in (401, 403):
        return AIAnalysisError("AI analysis failed: provider authentication error.")
    if code in (400, 404):
        return AIAnalysisError("AI analysis failed: invalid model or request configuration.")
    if code == 429:
        return AIAnalysisError("AI analysis failed: provider rate limit exceeded.")
    if code in (408, 504):
        return AIAnalysisError("AI analysis failed: request timed out.")
    if code in (500, 502, 503):
        return AIAnalysisError("AI analysis failed: provider service unavailable.")
    return AIAnalysisError("AI analysis failed: provider returned an error.")


def analyze_lead_with_gemini(
    company_name: str,
    service_required: str,
    enquiry_description: str,
    app_settings: Settings = default_settings,
) -> AIAnalysis:
    """Call Google Gemini using the official google-genai SDK and return validated AIAnalysis."""
    if app_settings.ai_provider.strip().lower() != "gemini":
        raise AIAnalysisError("AI analysis failed: unsupported AI provider configuration.")

    api_key = app_settings.gemini_api_key.strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise AIAnalysisError("AI analysis failed: missing Gemini API key configuration.")

    model_name = app_settings.gemini_model.strip()
    if not model_name:
        raise AIAnalysisError("AI analysis failed: missing Gemini model configuration.")

    system_prompt = load_analysis_prompt()
    user_content = build_user_content(company_name, service_required, enquiry_description)
    timeout_ms = max(1000, int(app_settings.gemini_timeout_seconds * 1000))

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        response = client.models.generate_content(
            model=model_name,
            contents=user_content,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                response_schema=_gemini_response_schema(),
                temperature=0.1,
            ),
        )
    except genai_errors.APIError as exc:
        logger.warning("Gemini APIError encountered (code=%s).", getattr(exc, "code", None))
        raise _map_api_error(exc) from exc
    except TimeoutError as exc:
        logger.warning("Gemini request timed out.")
        raise AIAnalysisError("AI analysis failed: request timed out.") from exc
    except (ConnectionError, OSError) as exc:
        logger.warning("Network error while calling Gemini.")
        raise AIAnalysisError("AI analysis failed: network connection error.") from exc
    except Exception as exc:
        exc_name = type(exc).__name__.lower()
        if "timeout" in exc_name:
            logger.warning("Gemini HTTP client timed out (%s).", type(exc).__name__)
            raise AIAnalysisError("AI analysis failed: request timed out.") from exc
        logger.warning("Unexpected Gemini client failure (%s).", type(exc).__name__)
        raise AIAnalysisError("AI analysis failed: provider service error.") from exc

    _check_response_completeness(response)
    return validate_ai_json(getattr(response, "text", None))


def get_lead_analyzer() -> LeadAnalyzerFn:
    """FastAPI dependency returning the active lead analyzer callable."""
    return analyze_lead_with_gemini
