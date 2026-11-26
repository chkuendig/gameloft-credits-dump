#!/usr/bin/env python3
"""
Ice Age Adventures Credits Extractor

This script:
1. Extracts credits.json and english.loc from the ARK archive
2. Combines them into a formatted credits listing

Usage:
    python3 extract_credits.py

Output files:
    raw_data/credits.json    - Original credits structure (with STR_ keys)
    raw_data/english.loc     - Original localization binary
    credits.txt              - Formatted credits output
"""

import struct
import zlib
import json
import os
from pathlib import Path

# Paths
SCRIPT_DIR = Path(__file__).parent
ARK_PATH = SCRIPT_DIR / 'data' / '0000_iaadata_dx.ark'

# Output directories
RAW_DIR = SCRIPT_DIR / 'raw_data'

# XXTEA key found in IceAgeAdventure.exe at 0x00c649a8
XXTEA_KEY = bytes([
    0x4F, 0x94, 0x32, 0x01,
    0xA1, 0x5B, 0x02, 0x00,
    0x4F, 0x94, 0x32, 0x01,
    0xB5, 0x88, 0x99, 0x00
])


def xxtea_decrypt(data: bytes, key: bytes, delta: int = 0x9E3779B9) -> bytes:
    """XXTEA block cipher decryption."""
    n = len(data) // 4
    if n < 2:
        return data

    v = list(struct.unpack('<%dI' % n, data[:n*4]))
    k = list(struct.unpack('<4I', key[:16]))

    q = 6 + 52 // n
    total = (q * delta) & 0xFFFFFFFF

    while total != 0:
        e = (total >> 2) & 3
        for p in range(n - 1, 0, -1):
            z = v[p - 1]
            y = v[(p + 1) % n]
            m = (((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((total ^ y) + (k[(p & 3) ^ e] ^ z))
            v[p] = (v[p] - m) & 0xFFFFFFFF

        z = v[n - 1]
        y = v[1]
        m = (((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4))) ^ ((total ^ y) + (k[e] ^ z))
        v[0] = (v[0] - m) & 0xFFFFFFFF

        total = (total - delta) & 0xFFFFFFFF

    return struct.pack('<%dI' % n, *v)


def extract_file_from_ark(ark_path: Path, filename: str) -> bytes:
    """Extract a specific file from the ARK archive."""
    with open(ark_path, 'rb') as f:
        # Read header
        header = f.read(16)
        num_files = struct.unpack('<I', header[0:4])[0]
        table_offset = struct.unpack('<I', header[4:8])[0]

        # Read and decrypt file table
        f.seek(table_offset)
        table_size = num_files * 168
        encrypted_table = f.read(table_size)
        decrypted_table = xxtea_decrypt(encrypted_table, XXTEA_KEY)

        # Find the file
        for i in range(num_files):
            entry_data = decrypted_table[i*168:(i+1)*168]
            name = entry_data[0:64].rstrip(b'\x00').decode('utf-8', errors='ignore')
            offset, size, zsize, esize = struct.unpack('<IIII', entry_data[128:144])

            if name == filename:
                f.seek(offset)
                read_size = esize if esize > 0 else (zsize if zsize > 0 else size)
                raw_data = f.read(read_size)

                # Decrypt if needed
                if esize > 0:
                    padded = raw_data
                    if len(padded) % 4 != 0:
                        padded = padded + b'\x00' * (4 - len(padded) % 4)
                    data = xxtea_decrypt(padded, XXTEA_KEY)[:zsize]
                else:
                    data = raw_data

                # Decompress if needed
                if zsize > 0 and zsize < size:
                    return zlib.decompress(data)

                return data

    raise FileNotFoundError(f"{filename} not found in archive")


def parse_loc_file(data: bytes) -> dict:
    """Parse a .loc localization file into a dictionary.

    Layout: uint32 record count, then per record a length-prefixed ASCII key
    (uint32 byte count) and a length-prefixed UTF-16LE value (uint32 count of
    UTF-16 code units). Nothing is null-terminated.
    """
    strings = {}
    count, = struct.unpack_from('<I', data, 0)
    pos = 4

    for _ in range(count):
        key_len, = struct.unpack_from('<I', data, pos)
        pos += 4
        key = data[pos:pos + key_len].decode('ascii')
        pos += key_len

        value_len, = struct.unpack_from('<I', data, pos)
        pos += 4
        strings[key] = data[pos:pos + value_len * 2].decode('utf-16-le')
        pos += value_len * 2

    if pos != len(data):
        raise ValueError(f'.loc parse ended at {pos}, expected {len(data)}')

    return strings


def resolve_credits(credits_data: dict, strings: dict) -> dict:
    """Replace STR_ keys with actual values from localization."""
    resolved = {'credits': []}

    for entry in credits_data.get('credits', []):
        title_key = entry.get('title', '')
        title = strings.get(title_key, title_key)

        resolved_entry = {'key': title_key, 'title': title}

        if 'names' in entry:
            resolved_entry['names'] = []
            for name_key in entry['names']:
                if name_key not in strings:
                    print(f'   WARNING: unresolved string {name_key}')
                name = strings.get(name_key, name_key)
                resolved_entry['names'].append(name)

        resolved['credits'].append(resolved_entry)

    return resolved


def format_mobygames(credits_data: dict) -> str:
    """Format credits for MobyGames submission."""
    lines = []
    current_group = None

    # Group mappings - map section headers to MobyGames group names
    group_headers = {
        'Auckland Studio': 'Gameloft Auckland',
        'R&D': 'Gameloft Auckland R&D',
        'Local QA': 'Gameloft Auckland QA',
        'Japan Team': 'Gameloft Japan',
        'Korea Team': 'Gameloft Korea',
        'CLJ QA Team': 'Gameloft Cluj (Romania)',
        'SOF QA Team': 'Gameloft Sofia (Bulgaria)',
        'QA Tracking Team': 'Gameloft Cluj QA Tracking',
        'JO2 Tracking Team': 'Gameloft Indonesia',
    }

    # Roles that indicate a new group
    group_only_titles = set(group_headers.keys()) | {
        'Ice Age Adventures', 'INFO: www.gameloft.com', 'CREDITS',
        'Kia Ora! Thanks for playing!', '© Gameloft 2015'
    }

    # Skip these entries
    skip_titles = {
        'Ice Age Adventures', 'INFO: www.gameloft.com', 'CREDITS',
        'Kia Ora! Thanks for playing!', '© Gameloft 2015',
        'STR_FOX', 'STR_CANONICAL', 'STR_JP_FONT', 'STR_TH_FONT', 'STR_ENGINE'
    }

    # Start with Gameloft as first group
    lines.append('Gameloft')
    lines.append('')

    for entry in credits_data.get('credits', []):
        title = entry.get('title', '').strip()

        # The game emits both Vietnam headers back to back, then the Hanoi names,
        # then the Saigon names, so group these by key prefix instead.
        if title in ('VIETNAMESE TEAM', 'Hanoi Studio'):
            continue
        key = entry.get('key', '')
        vietnam_group = ('Gameloft Vietnam (Hanoi Studio)' if key.startswith('STR_HAN_')
                         else 'Gameloft Vietnam' if key.startswith('STR_SAI_') else None)
        if vietnam_group and vietnam_group != current_group:
            current_group = vietnam_group
            lines += ['', current_group, '']

        # Skip certain entries
        if title in skip_titles or title.startswith('STR_') or title.startswith('Palatino'):
            continue

        # Check if this is a group header
        if title in group_headers:
            current_group = group_headers[title]
            lines.append('')
            lines.append(current_group)
            lines.append('')
            continue

        # Skip titles without names that aren't group headers
        if 'names' not in entry:
            continue

        names = entry.get('names', [])
        # Filter out unresolved STR_ keys
        names = [' '.join(n.split()) for n in names if not n.startswith('STR_') and n.strip()]

        if not names:
            continue

        # Normalize role title
        role = title
        # Remove trailing numbers and normalize
        role = role.rstrip('0123456789').strip()

        # Handle special cases for voice actors
        if role == 'Actors':
            lines.append('Actors')
            for name in names:
                # Parse "Character -- Actor" format
                if ' -- ' in name:
                    char, actor = name.split(' -- ', 1)
                    lines.append(f'{actor} ({char})')
                else:
                    lines.append(name)
            lines.append('')
            continue

        # Standard role + names
        lines.append(role)
        for name in names:
            lines.append(name)
        lines.append('')

    # Clean up multiple blank lines
    result = []
    prev_blank = False
    for line in lines:
        if line == '':
            if not prev_blank:
                result.append(line)
            prev_blank = True
        else:
            result.append(line)
            prev_blank = False

    return '\n'.join(result).strip()


def main():
    print("=" * 60)
    print("Ice Age Adventures Credits Extractor")
    print("=" * 60)

    # Create output directory
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # Step 1: Extract files from ARK
    print("\n[1/4] Extracting credits.json from ARK...")
    credits_raw = extract_file_from_ark(ARK_PATH, 'credits.json')
    credits_structure = json.loads(credits_raw.decode('utf-8'))

    # Save raw credits.json
    with open(RAW_DIR / 'credits.json', 'w', encoding='utf-8') as f:
        json.dump(credits_structure, f, indent=2, ensure_ascii=False)
    print(f"   Saved to {RAW_DIR / 'credits.json'}")

    print("\n[2/4] Extracting english.loc from ARK...")
    loc_raw = extract_file_from_ark(ARK_PATH, 'english.loc')

    # Save raw english.loc
    with open(RAW_DIR / 'english.loc', 'wb') as f:
        f.write(loc_raw)
    print(f"   Saved to {RAW_DIR / 'english.loc'} ({len(loc_raw)} bytes)")

    # Step 2: Parse localization and combine
    print("\n[3/4] Parsing localization strings...")
    strings = parse_loc_file(loc_raw)
    print(f"   Parsed {len(strings)} strings")

    # Resolve credits
    print("\n[4/4] Generating MobyGames format...")
    credits_resolved = resolve_credits(credits_structure, strings)

    with open(RAW_DIR / 'credits_resolved.json', 'w', encoding='utf-8') as f:
        json.dump(credits_resolved, f, indent=2, ensure_ascii=False)

    # Format for MobyGames
    mobygames_text = format_mobygames(credits_resolved)
    credits_path = SCRIPT_DIR / 'credits.txt'
    with open(credits_path, 'w', encoding='utf-8') as f:
        f.write(mobygames_text)
    print(f"   Saved to {credits_path}")

    print("\n" + "=" * 60)
    print("Done! Output files:")
    print(f"  - {RAW_DIR / 'credits.json'}")
    print(f"  - {RAW_DIR / 'english.loc'}")
    print(f"  - {credits_path}")
    print("=" * 60)


if __name__ == '__main__':
    main()
