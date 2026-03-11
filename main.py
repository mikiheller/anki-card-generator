"""Main entry point: parse ChatGPT export, extract Anki cards, store in DB."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from db import (
    get_approved_cards,
    get_card_stats,
    get_processed_ids,
    init_db,
    insert_candidate_cards,
    mark_conversations_processed,
)
from extract_cards import process_conversations
from parse_export import parse_conversations_file


def cmd_extract(args):
    """Parse a ChatGPT export and extract candidate Anki cards."""
    export_path = Path(args.file)
    if not export_path.exists():
        print(f"Error: file not found: {export_path}")
        sys.exit(1)

    init_db()

    print(f"Parsing {export_path}...")
    conversations = parse_conversations_file(export_path)
    print(f"Found {len(conversations)} conversations\n")

    already_processed = get_processed_ids()
    new_count = sum(1 for c in conversations if c.id not in already_processed)
    print(f"Already processed: {len(already_processed)}")
    print(f"New to process: {new_count}\n")

    if new_count == 0:
        print("Nothing new to process.")
        return

    cards = process_conversations(conversations, already_processed)

    if cards:
        insert_candidate_cards(cards)
        print(f"\nStored {len(cards)} candidate cards in the database.")

    processed_ids = [c.id for c in conversations if c.id not in already_processed]
    processed_titles = [c.title for c in conversations if c.id not in already_processed]
    mark_conversations_processed(processed_ids, processed_titles)

    stats = get_card_stats()
    print(f"\nCard stats: {stats['pending']} pending review, "
          f"{stats['approved']} approved, {stats['rejected']} rejected")


def cmd_export(args):
    """Export approved cards to CSV (Anki-importable)."""
    init_db()
    cards = get_approved_cards()

    if not cards:
        print("No approved cards to export.")
        return

    output = Path(args.output)
    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter="\t")
        for card in cards:
            writer.writerow([card["front"], card["back"], card["tags"]])

    print(f"Exported {len(cards)} cards to {output}")
    print("Import into Anki: File → Import, select the TSV file, set separator to Tab")


def cmd_stats(args):
    """Show current card statistics."""
    init_db()
    stats = get_card_stats()
    processed = len(get_processed_ids())

    print(f"Conversations processed: {processed}")
    print(f"Total candidate cards:   {stats['total']}")
    print(f"  Pending review:        {stats['pending']}")
    print(f"  Approved:              {stats['approved']}")
    print(f"  Edited:                {stats['edited']}")
    print(f"  Rejected:              {stats['rejected']}")


def main():
    parser = argparse.ArgumentParser(description="Extract Anki cards from ChatGPT conversations")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    extract_parser = subparsers.add_parser("extract", help="Extract cards from a ChatGPT export")
    extract_parser.add_argument("file", help="Path to conversations.json")
    extract_parser.set_defaults(func=cmd_extract)

    export_parser = subparsers.add_parser("export", help="Export approved cards to CSV")
    export_parser.add_argument("-o", "--output", default="anki_cards.csv", help="Output CSV path")
    export_parser.set_defaults(func=cmd_export)

    stats_parser = subparsers.add_parser("stats", help="Show card statistics")
    stats_parser.set_defaults(func=cmd_stats)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
