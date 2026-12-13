"""Google Gemini-backed natural-language voice command parser for logistics automation."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Callable, Optional

from app.n8n.n8n_schemas import ParsedVoiceCommand

logger = logging.getLogger(__name__)

_VOICE_SYSTEM_INSTRUCTION = """You extract structured logistics automation commands from transcribed speech.
Return ONLY valid JSON matching this schema:
{
  "action": "check_status" | "notify_customer" | "track_shipment" | "check_documents" | "check_blockers" | "escalate_delay" | "clarify",
  "shipment_id": string or null,
  "customer_name": string or null,
  "customer_email": string or null,
  "customer_phone": string or null,
  "delivery_query": string or null,
  "notify_customer": boolean,
  "needs_clarification": boolean,
  "clarification_question": string or null,
  "requires_human_approval": boolean,
  "confidence": number between 0 and 1
}
RULES:
- NEVER invent a shipment_id, email, or phone number that is not explicitly spoken in the transcript or default context.
- If user says "shipment 1025" or "SH001" or "EXP-2026-0418", extract that exact identifier (e.g. "1025", "SH001", "EXP-2026-0418"). If the user omits a shipment ID in speech, use the default active shipment context.
- Map role commands cleanly:
  * "show pending documents" / "check missing documents" / "invoice" / "packing list" -> action="check_documents"
  * "check shipment status" / "show pending booking requests" / "create shipment" / "update shipment coordination" / "update clearance status" -> action="check_status"
  * "show assigned deliveries" / "update pickup status" / "mark shipment as dispatched" / "track shipment" -> action="track_shipment"
  * "confirm a booking" / "notify customer" / "send email" / "whatsapp" -> action="notify_customer"
  * "escalate delay" / "delayed" -> action="escalate_delay"
- Set notify_customer=true whenever external customer communication (email/WhatsApp/notify customer) is requested.
- Set requires_human_approval=true for sensitive mutations or external notifications (confirm booking, mark dispatched, update pickup, update clearance, notify customer, escalate delay).
- Only set needs_clarification=true when BOTH the action is completely unrecognizable AND no shipment context exists."""


def _deterministic_parse_voice(
    transcript: str,
    default_shipment_id: Optional[str] = None,
) -> ParsedVoiceCommand:
    """Strict deterministic parser used when GEMINI_API_KEY is absent or in unit tests."""
    text = transcript.strip()
    lowered = text.lower()

    # Match EXP-2026-0418, SHP-1025, SHP001, SH001, or "shipment 1025"
    shp_id: Optional[str] = None
    m_code = re.search(r"\b((?:EXP|SHP)-[A-Z0-9-]+|SHP\d+|SH\d+)\b", text, re.IGNORECASE)
    if m_code:
        shp_id = m_code.group(1).upper()
    else:
        m_spoken = re.search(r"\bshipment\s+(?:id\s+|number\s+|#\s*)?([A-Za-z0-9-]{2,24})\b", text, re.IGNORECASE)
        if m_spoken:
            candidate = m_spoken.group(1).strip()
            if candidate.lower() not in {"status", "is", "has", "for", "of", "and", "about", "as", "to", "update", "delay", "coordination"}:
                shp_id = candidate.upper() if re.search(r"[a-zA-Z]", candidate) else candidate

    if not shp_id and default_shipment_id:
        shp_id = default_shipment_id

    email_match = re.search(r"([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})", text)
    phone_match = re.search(r"(\+\d{8,15})", text)

    notify = any(
        kw in lowered
        for kw in (
            "notify",
            "send email",
            "email customer",
            "whatsapp",
            "alert customer",
            "message customer",
            "inform customer",
            "confirm a booking",
            "confirm booking",
        )
    )
    is_docs = any(
        kw in lowered
        for kw in ("document", "documents", "invoice", "packing list", "bill of lading", "missing", "clearance")
    )
    is_blockers = any(kw in lowered for kw in ("blocker", "problem", "issue", "error"))
    is_delay = "delay" in lowered or "late" in lowered
    is_track = any(
        kw in lowered
        for kw in ("track", "where is", "delivery", "deliveries", "pickup", "dispatched", "dispatch")
    )
    is_status_or_ops = any(
        kw in lowered
        for kw in ("check", "status", "shipment", "booking", "coordination", "create", "show")
    )
    is_sensitive_mutation = any(
        kw in lowered
        for kw in ("confirm", "dispatch", "dispatched", "update pickup", "update clearance", "mark ")
    )

    if notify:
        action = "notify_customer"
    elif is_delay:
        action = "escalate_delay"
    elif is_docs:
        action = "check_documents"
    elif is_blockers:
        action = "check_blockers"
    elif is_track:
        action = "track_shipment"
    elif is_status_or_ops:
        action = "check_status"
    else:
        action = "clarify"

    needs_clarification = action == "clarify" or shp_id is None
    clarification_question: Optional[str] = None
    if shp_id is None:
        clarification_question = (
            "Which shipment ID should I inspect or notify about (for example, EXP-2026-0418 or 1025)?"
        )
    elif action == "clarify":
        clarification_question = (
            f"What action would you like me to perform on shipment {shp_id} "
            "(check status, inspect documents, check blockers, or notify customer)?"
        )

    return ParsedVoiceCommand(
        action=action,  # type: ignore[arg-type]
        shipment_id=shp_id,
        customer_email=email_match.group(1) if email_match else None,
        customer_phone=phone_match.group(1) if phone_match else None,
        delivery_query=text if is_track or notify else None,
        notify_customer=notify,
        needs_clarification=needs_clarification,
        clarification_question=clarification_question,
        requires_human_approval=notify or is_delay or is_sensitive_mutation,
        confidence=0.88 if not needs_clarification else 0.45,
    )


def parse_voice_command_with_gemini(
    transcript: str,
    *,
    default_shipment_id: Optional[str] = None,
    gemini_parser_fn: Optional[Callable[[str, Optional[str]], ParsedVoiceCommand]] = None,
) -> ParsedVoiceCommand:
    """Parse natural-language speech via Google Gemini API with strict deterministic fallback."""
    if gemini_parser_fn is not None:
        return gemini_parser_fn(transcript, default_shipment_id)

    api_key = os.getenv("GEMINI_API_KEY", "").strip() or os.getenv("GOOGLE_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"

    if not api_key:
        return _deterministic_parse_voice(transcript, default_shipment_id)

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = (
            f"Default active shipment context (if user omitted shipment ID): {default_shipment_id or 'None'}\n"
            f"Spoken transcript: {transcript}"
        )
        res = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=_VOICE_SYSTEM_INSTRUCTION,
                temperature=0.0,
                max_output_tokens=350,
            ),
        )
        raw = (res.text or "").strip()
        raw = re.sub(r"^```json\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        parsed_json = json.loads(raw)
        if not parsed_json.get("shipment_id") and default_shipment_id:
            if not parsed_json.get("needs_clarification"):
                parsed_json["shipment_id"] = default_shipment_id
        llm_parsed = ParsedVoiceCommand(**parsed_json)
        if llm_parsed.needs_clarification or llm_parsed.action == "clarify":
            det = _deterministic_parse_voice(transcript, default_shipment_id)
            if not det.needs_clarification:
                return det
        return llm_parsed
    except Exception as exc:
        logger.warning("Gemini voice parsing fell back to deterministic parser (%s)", type(exc).__name__)
        return _deterministic_parse_voice(transcript, default_shipment_id)
