#!/usr/bin/env python3
"""
Credits Extractor for Shark Dash

Parses the .lang localization files and extracts game credits.

The .lang format uses #$# delimited key-value pairs with embedded
font codes (#F23 for headers, #F10 for regular text, #n for newlines).

Credits are bounded by marker keys:
  STR_ABOUT_HAN_START / STR_ABOUT_HAN_END  (Hanoi Studio version)
  STR_ABOUT_START / STR_ABOUT_END           (Barcelona version)

Usage:
    python3 extract_credits.py <lang_file> [output_file]
    python3 extract_credits.py <lang_file> [output_file] --section=barcelona

Example:
    python3 extract_credits.py raw_data/texts_en.lang credits.txt
"""

import re
import sys


def parse_lang_file(data: str) -> dict:
    """
    Parse a Gameloft .lang localization file.

    Format: KEY#$#Value#$#KEY2#$#Value2#$#...

    Args:
        data: Raw text content from the .lang file

    Returns:
        Dictionary mapping string keys to their raw values (with font codes)
    """
    strings = {}
    parts = data.split('#$#')

    i = 0
    while i < len(parts) - 1:
        key = parts[i].strip()
        value = parts[i + 1]

        if key:
            strings[key] = value
        i += 2

    return strings


def strip_font_codes(value: str) -> str:
    """Remove Gameloft font formatting codes from a string."""
    result = value
    result = result.replace('#n', '\n')
    result = re.sub(r'#F\d{2}', '', result)
    return result.strip()


def is_header(value: str) -> bool:
    """Check if a .lang value uses the header font (#F23)."""
    return value.startswith('#F23')


def extract_credits(strings: dict, start_key: str, end_key: str,
                    version_key: str = None) -> list:
    """
    Extract credit entries between start and end marker keys.

    Returns a list of dicts with 'role' and 'names' fields.
    """
    # Get ordered keys between START and END
    all_keys = list(strings.keys())

    try:
        start_idx = all_keys.index(start_key)
        end_idx = all_keys.index(end_key)
    except ValueError as e:
        print(f"Warning: Marker key not found: {e}")
        return []

    credit_keys = all_keys[start_idx:end_idx + 1]

    # Skip the START, END, and VERSION marker keys
    skip_keys = {start_key, end_key}
    if version_key:
        skip_keys.add(version_key)

    credits = []
    current_role = None

    for key in credit_keys:
        if key in skip_keys:
            continue

        value = strings[key]
        clean = strip_font_codes(value)

        if not clean:
            continue

        if is_header(value):
            current_role = {'role': clean, 'names': []}
            credits.append(current_role)
        else:
            if current_role is None:
                current_role = {'role': '', 'names': []}
                credits.append(current_role)
            current_role['names'].append(clean)

    return credits


def format_credits_text(credits: list, title: str) -> str:
    """Format credits as a readable text file."""
    lines = []
    lines.append("=" * 60)
    lines.append(title)
    lines.append("=" * 60)

    for entry in credits:
        if entry['role']:
            lines.append("")
            lines.append(entry['role'])
        for name in entry['names']:
            lines.append(f"    {name}")

    lines.append("")
    lines.append("=" * 60)

    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    lang_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else 'credits.txt'

    # Parse --section flag
    section = 'hanoi'
    for arg in sys.argv:
        if arg.startswith('--section='):
            section = arg.split('=')[1].lower()

    print(f"Parsing {lang_path}...")

    with open(lang_path, 'r', encoding='utf-8') as f:
        data = f.read()

    strings = parse_lang_file(data)
    print(f"  Found {len(strings)} strings")

    if section == 'barcelona':
        start_key = 'STR_ABOUT_START'
        end_key = 'STR_ABOUT_END'
        version_key = 'STR_ABOUT_VERSION'
        title = 'SHARK DASH - CREDITS (Barcelona Studio)'
    else:
        start_key = 'STR_ABOUT_HAN_START'
        end_key = 'STR_ABOUT_HAN_END'
        version_key = 'STR_ABOUT_HAN_VERSION'
        title = 'SHARK DASH - CREDITS (Hanoi Studio)'

    print(f"  Extracting {section} credits ({start_key} to {end_key})...")

    credits = extract_credits(strings, start_key, end_key, version_key)

    if not credits:
        print("  No credits found!")
        sys.exit(1)

    # Count names
    total_names = sum(len(e['names']) for e in credits)
    print(f"  Found {len(credits)} roles, {total_names} names")

    # Save text output
    credits_text = format_credits_text(credits, title)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(credits_text)
    print(f"\nCredits saved to {output_path}")



if __name__ == '__main__':
    main()
