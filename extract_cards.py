"""Send conversations to GPT-5.4 and extract candidate Anki cards using structured outputs."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import List, Optional

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

from parse_export import Conversation

load_dotenv()

MODEL = "gpt-5.4"
MAX_TRANSCRIPT_CHARS = 800_000  # stay well within context window


class AnkiCard(BaseModel):
    front: str
    back: str
    tags: List[str] = []
    source_quote: str = ""


class ExtractionResult(BaseModel):
    cards: List[AnkiCard] = []
    skipped_reason: Optional[str] = None


SYSTEM_PROMPT = """\
You are an expert at identifying memorable, Anki-worthy facts from conversations.

Your job: read through a conversation between a user and an AI assistant, and extract
any facts, insights, or pieces of knowledge that would make good spaced-repetition
flashcards.

Guidelines for what makes a good Anki card:
- SPECIFIC and FACTUAL — not vague opinions or general advice
- SURPRISING or NON-OBVIOUS — things most people wouldn't know
- ATOMIC — one clear fact per card, not compound questions
- VERIFIABLE — the fact should be objectively true
- MEMORABLE — genuinely interesting or useful to remember

Guidelines for card format:
- Front: A clear, specific question that tests recall of the fact
- Back: A concise, direct answer (1-3 sentences max)
- Tags: 1-3 relevant topic tags (e.g., "history", "science", "linguistics")
- Source quote: The relevant snippet from the conversation that contains this fact

What to SKIP:
- Coding help, debugging, or technical implementation details
- Personal opinions or subjective advice
- Things that are common knowledge
- Conversation logistics ("can you help me with...", "thanks!", etc.)
- Vague or unverifiable claims

If the conversation has NO Anki-worthy facts, return an empty cards list with a
skipped_reason explaining why (e.g., "Conversation is purely about coding implementation").
"""


def extract_cards_from_conversation(
    client: OpenAI,
    conversation: Conversation,
) -> ExtractionResult:
    """Analyze a single conversation and return candidate Anki cards."""
    transcript = conversation.as_transcript()

    if len(transcript) > MAX_TRANSCRIPT_CHARS:
        transcript = transcript[:MAX_TRANSCRIPT_CHARS] + "\n\n[... truncated ...]"

    response = client.responses.parse(
        model=MODEL,
        instructions=SYSTEM_PROMPT,
        input=[{"role": "user", "content": f"Conversation title: \"{conversation.title}\"\n\n{transcript}"}],
        text_format=ExtractionResult,
    )

    return response.output_parsed


def process_conversations(
    conversations: list[Conversation],
    already_processed: set[str] | None = None,
    min_messages: int = 4,
    min_chars: int = 200,
) -> list[dict]:
    """Process a batch of conversations and return all candidate cards.

    Returns a list of dicts with card data + conversation metadata.
    """
    client = OpenAI()
    already_processed = already_processed or set()

    all_cards = []
    skipped = 0
    errors = 0

    for i, conv in enumerate(conversations):
        if conv.id in already_processed:
            skipped += 1
            continue

        if conv.message_count() < min_messages or conv.total_text_length() < min_chars:
            skipped += 1
            continue

        print(f"[{i + 1}/{len(conversations)}] Analyzing: \"{conv.title}\" "
              f"({conv.message_count()} messages, {conv.total_text_length():,} chars)")

        try:
            result = extract_cards_from_conversation(client, conv)

            if result.cards:
                print(f"  → Found {len(result.cards)} candidate card(s)")
                for card in result.cards:
                    all_cards.append({
                        "front": card.front,
                        "back": card.back,
                        "tags": "; ".join(card.tags),
                        "source_quote": card.source_quote,
                        "conversation_title": conv.title,
                        "conversation_id": conv.id,
                    })
            else:
                reason = result.skipped_reason or "no facts found"
                print(f"  → Skipped: {reason}")

        except Exception as e:
            errors += 1
            print(f"  → Error: {e}")

    print(f"\nDone. {len(all_cards)} cards from {len(conversations)} conversations "
          f"({skipped} skipped, {errors} errors)")

    return all_cards
