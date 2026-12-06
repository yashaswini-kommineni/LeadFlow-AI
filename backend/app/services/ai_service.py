"""Gemini AI lead analysis service with strict validation, retries, and failure handling."""

from collections.abc import Callable
import json
from pathlib import Path
import time

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

from backend.app.core.config import Settings, settings as default_settings
from backend.app.core.logging_config import get_logger
from backend.app.schemas.ai import AIAnalysis

logger = get_logger("ai_service")

PROMPT_FILE_PATH = Path(__file__).resolve().parent.parent / "prompts" / "lead_analysis.txt"

LeadAnalyzerFn = Callable[[str, str, str], AIAnalysis]
SleepFn = Callable[[float], None]


class AIAnalysisError(Exception):
    """Sanitized exception raised when AI lead analysis fails or returns invalid data."""

    def __init__(
        self,
        user_message: str,
        retryable: bool = False,
        retry_count: int = 0,
    ) -> None:
        super().__init__(user_message)
        self.user_message = user_message
        self.retryable = retryable
        self.retry_count = retry_count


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
        raise AIAnalysisError("AI analysis failed: empty response from model.", retryable=False)

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise AIAnalysisError("AI analysis failed: malformed JSON response.", retryable=False) from exc

    try:
        return AIAnalysis.model_validate(parsed)
    except ValidationError as exc:
        raise AIAnalysisError(
            "AI analysis failed: response did not match the required schema.",
            retryable=False,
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
        raise AIAnalysisError("AI analysis failed: model returned no candidates.", retryable=False)

    if candidates:
        finish_reason = getattr(candidates[0], "finish_reason", None)
        if finish_reason is not None:
            reason_str = str(finish_reason).upper()
            if "STOP" not in reason_str:
                raise AIAnalysisError(
                    "AI analysis failed: model response was blocked or incomplete.",
                    retryable=False,
                )


def _map_api_error(exc: genai_errors.APIError) -> AIAnalysisError:
    """Map Google Gen AI SDK APIError status codes to sanitized, retry-classified errors."""
    code = getattr(exc, "code", None)
    if code in (401, 403):
        return AIAnalysisError("AI analysis failed: provider authentication error.", retryable=False)
    if code in (400, 404):
        return AIAnalysisError("AI analysis failed: invalid model or request configuration.", retryable=False)
    if code == 429:
        return AIAnalysisError("AI analysis failed: provider rate limit exceeded.", retryable=True)
    if code in (408, 504):
        return AIAnalysisError("AI analysis failed: request timed out.", retryable=True)
    if code in (500, 502, 503):
        return AIAnalysisError("AI analysis failed: provider service unavailable.", retryable=True)
    return AIAnalysisError("AI analysis failed: provider returned an error.", retryable=False)


def analyze_lead_with_gemini(
    company_name: str,
    service_required: str,
    enquiry_description: str,
    app_settings: Settings = default_settings,
) -> AIAnalysis:
    """Call Google Gemini using the official google-genai SDK and return validated AIAnalysis."""
    if app_settings.ai_provider.strip().lower() != "gemini":
        raise AIAnalysisError("AI analysis failed: unsupported AI provider configuration.", retryable=False)

    api_key = app_settings.gemini_api_key.strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise AIAnalysisError("AI analysis failed: missing Gemini API key configuration.", retryable=False)

    model_name = app_settings.gemini_model.strip()
    if not model_name:
        raise AIAnalysisError("AI analysis failed: missing Gemini model configuration.", retryable=False)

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
        raise AIAnalysisError("AI analysis failed: request timed out.", retryable=True) from exc
    except (ConnectionError, OSError) as exc:
        logger.warning("Network error while calling Gemini.")
        raise AIAnalysisError("AI analysis failed: network connection error.", retryable=True) from exc
    except Exception as exc:
        exc_name = type(exc).__name__.lower()
        if "timeout" in exc_name:
            logger.warning("Gemini HTTP client timed out (%s).", type(exc).__name__)
            raise AIAnalysisError("AI analysis failed: request timed out.", retryable=True) from exc
        logger.warning("Unexpected Gemini client failure (%s).", type(exc).__name__)
        raise AIAnalysisError("AI analysis failed: provider service error.", retryable=False) from exc

    _check_response_completeness(response)
    return validate_ai_json(getattr(response, "text", None))


def run_ai_with_retries(
    analyzer: LeadAnalyzerFn,
    company_name: str,
    service_required: str,
    enquiry_description: str,
    app_settings: Settings = default_settings,
    sleep_fn: SleepFn = time.sleep,
    lead_id: int | None = None,
) -> tuple[AIAnalysis, int]:
    """Execute AI analysis with bounded exponential backoff for transient errors only.

    Returns (validated AIAnalysis, retry_count) where retry_count is the number of
    retries performed (0 if succeeded on the first attempt).
    """
    max_attempts = max(1, app_settings.ai_max_attempts)
    base_delay = max(0.0, app_settings.ai_retry_base_delay_seconds)
    max_delay = max(base_delay, app_settings.ai_retry_max_delay_seconds)

    for attempt in range(1, max_attempts + 1):
        try:
            analysis = analyzer(company_name, service_required, enquiry_description)
            return analysis, attempt - 1
        except AIAnalysisError as exc:
            retries_done = attempt - 1
            if not exc.retryable or attempt >= max_attempts:
                if exc.retryable and attempt >= max_attempts and max_attempts > 1:
                    logger.error(
                        "lead_id=%s stage=ai_analysis event=retries_exhausted attempts=%s",
                        lead_id,
                        attempt,
                    )
                raise AIAnalysisError(
                    exc.user_message,
                    retryable=exc.retryable,
                    retry_count=retries_done,
                ) from exc

            delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
            logger.warning(
                "lead_id=%s stage=ai_analysis event=retry_scheduled attempt=%s next_delay_s=%.2f",
                lead_id,
                attempt,
                delay,
            )
            if delay > 0:
                sleep_fn(delay)

    raise AIAnalysisError("AI analysis failed.", retryable=False, retry_count=max_attempts - 1)


def get_lead_analyzer() -> LeadAnalyzerFn:
    """FastAPI dependency returning the active lead analyzer callable."""
    return analyze_lead_with_gemini
