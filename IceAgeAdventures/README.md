# Ice Age Adventures - Credit Extraction

Reverse engineering documentation and scripts for extracting credits from Ice Age Adventures.

**Game:** Ice Age Adventures
**Publisher:** Gameloft
**Platform:** Windows Phone 8 / Windows Store (Appx)
**Binary:** [ice_age_adventures_v1.3.0.10.xap](https://archive.org/details/ice_age_adventures_v1.3.0.10) (archive.org)

## Overview

The game assets are stored in a Gameloft ARK archive (v1.6). The file table is encrypted with [XXTEA](https://en.wikipedia.org/wiki/XXTEA) (128-bit block cipher), and individual files are compressed with zlib. The encryption key was found in the main executable using Ghidra.

## ARK Archive Format

### Header (16 bytes)

| Offset | Size | Description |
|--------|------|-------------|
| 0x00   | 4    | Number of files (uint32 LE) |
| 0x04   | 4    | File table offset (uint32 LE) |
| 0x08   | 4    | Version string ("1.6\0") |
| 0x0C   | 4    | Reserved/unknown |

### File Table

Located at the offset specified in the header. The entire file table is **encrypted with XXTEA**.

Each entry is 168 bytes:

| Offset | Size | Description |
|--------|------|-------------|
| 0x00   | 64   | Filename (null-terminated UTF-8) |
| 0x40   | 64   | Path (null-terminated UTF-8) |
| 0x80   | 4    | Data offset in archive (uint32 LE) |
| 0x84   | 4    | Uncompressed size (uint32 LE) |
| 0x88   | 4    | Compressed size - zsize (uint32 LE) |
| 0x8C   | 4    | Encrypted size - esize (uint32 LE) |
| 0x90   | 4    | Timestamp (uint32 LE) |
| 0x94   | 16   | MD5 hash |

If `esize > 0`, the file data is encrypted. If `esize == 0`, the file is only compressed.

### Archive Statistics

- **Total files**: 7,039
- **File table offset**: 81,292,227
- **Encrypted files**: 1,945 (esize > 0)
- **Unencrypted files**: 5,094 (esize == 0)

## XXTEA Encryption

The encryption key was found at virtual address `0x00c649a8` in `IceAgeAdventure.exe`:

```
00c649a8: 4f 94 32 01 a1 5b 02 00 4f 94 32 01 b5 88 99 00
```

As 4 DWORDs (little-endian): `0x01329440`, `0x00025ba1`, `0x01329440`, `0x009988b5`

### Finding the Key (Ghidra Decompilation)

The [ZenHax forum threads](http://zenhax.com/viewtopic.php@t=9173&start=20.html) identified that Gameloft's ARK archives use XXTEA encryption. The XXTEA algorithm always uses a [fixed delta constant](https://en.wikipedia.org/wiki/XXTEA) `0x9E3779B9` (derived from the golden ratio). Searching for known cryptographic constants in binaries is a standard reverse engineering technique (tools like [FindCrypt](https://github.com/you0708/ida/tree/master/idapython_tools/findcrypt) for IDA Pro automate this). The key was found by searching for `0x9E3779B9` in the binary with Ghidra, then tracing the decryption routines back to the key in the data section.

The decompiled decryption routine (simplified pseudocode):

```c
// XXTEA decryption - found by searching for delta constant 0x9E3779B9
void ark_decrypt(uint32_t *data, int num_words, uint32_t *key) {
    uint32_t delta = 0x9E3779B9;
    int rounds = 6 + 52 / num_words;
    uint32_t sum = rounds * delta;

    while (sum != 0) {
        int e = (sum >> 2) & 3;
        for (int p = num_words - 1; p > 0; p--) {
            uint32_t z = data[p - 1];
            uint32_t y = data[(p + 1) % num_words];
            data[p] -= (((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4)))
                      ^ ((sum ^ y) + (key[(p & 3) ^ e] ^ z));
        }
        // Handle first element (wraps around to last)
        uint32_t z = data[num_words - 1];
        uint32_t y = data[1];
        data[0] -= (((z >> 5) ^ (y << 2)) + ((y >> 3) ^ (z << 4)))
                  ^ ((sum ^ y) + (key[e] ^ z));
        sum -= delta;
    }
}

// The key is loaded from a hardcoded address in the data section
uint32_t key[4];
memcpy(key, (void*)0x00c649a8, 16);  // {0x01329440, 0x00025ba1, 0x01329440, 0x009988b5}

// File extraction: decrypt table, then decompress individual files
void extract_file(ark_header *hdr, int file_idx) {
    file_entry *entry = &hdr->decrypted_table[file_idx];
    byte *raw = read_at(entry->offset, entry->esize);

    if (entry->esize > 0)
        raw = ark_decrypt(raw, entry->esize / 4, key);  // decrypt first
    if (entry->zsize < entry->size)
        raw = zlib_decompress(raw, entry->zsize);        // then decompress
}
```

## Localization File Format (.loc)

Binary `.loc` files store localization strings:

- **Header**: Record count (uint32 LE)
- **Keys**: Length-prefixed ASCII strings (uint32 LE byte count), e.g. `STR_TITLE`
- **Values**: Length-prefixed UTF-16LE strings (uint32 LE count of UTF-16 code units)
- **Record**: `key length + key + value length + value` (nothing is null-terminated)

## Credits Structure

Credits are stored across two files in the ARK archive:

1. **`options/credits.json`** - Structure with localization string keys
2. **`english.loc`** - Actual text values

The JSON structure defines roles and name slots using string keys (`STR_*`), which are then resolved against the binary `.loc` file to get the actual text:

![credits.json showing the JSON structure with STR_ localization keys for roles and names](credits-json-structure.png)

The `.loc` file is a binary format with ASCII keys interspersed with UTF-16LE encoded values. Here you can see the `STR_PRODUCER` and `STR_DAD_PRODUCER_NAME` keys in the raw binary, with the actual names stored as UTF-16LE alongside them:

![english.loc opened in a text viewer showing STR_ keys mixed with binary data](english-loc-credits.png)

The full binary `.loc` file -- keys are readable as ASCII, values are UTF-16LE (showing as interleaved null bytes):

![Full overview of english.loc showing the binary localization format](english-loc-overview.png)

```
credits.json                    english.loc
┌───────────────────────┐      ┌──────────────────────────────┐
│ STR_EXECUTIVE_PRODUCER │ ──► │ "Executive Producers"         │
│ STR_EXEC_PROD_NAME1   │ ──► │ "Julie Beaugrand"            │
│ STR_EXEC_PROD_NAME2   │ ──► │ "Francois Gerner"            │
└───────────────────────┘      └──────────────────────────────┘
```

## Reproducing

No external dependencies needed -- uses only Python 3 stdlib.

```bash
# 1. Download the XAP from archive.org
wget https://archive.org/download/ice_age_adventures_v1.3.0.10/ice_age_adventures_v1.3.0.10.xap

# 2. Extract the ARK archive from the XAP (a XAP is just a ZIP)
unzip ice_age_adventures_v1.3.0.10.xap "data/0000_iaadata_dx.ark"

# 3. Run the extraction script
python3 extract_credits.py
```

The script decrypts the ARK archive, extracts `credits.json` and `english.loc`, parses the localization strings, and formats the credits for MobyGames.

## Output Files

| Path | Description |
|------|-------------|
| `raw_data/credits.json` | Credits structure from ARK (v1.3.0.10) |
| `raw_data/english.loc` | Binary localization file (v1.3.0.10) |
| `credits.txt` | Formatted credits listing |

## References

These projects work with variants of the Gameloft ARK format, though none directly supported the encryption used in Ice Age Adventures:

- [Pon3Ark](https://github.com/Arzaroth/Pon3Ark) - ARK extractor for My Little Pony (Gameloft)
- [luna-kit](https://github.com/ego-lay-atman-bay/luna-kit/) - Asset toolkit for My Little Pony Magic Princess (Gameloft), reads .ark files
- [QuickBMS](http://quickbms.aluigi.org) - Universal game archive extractor with user-written BMS scripts
- [ZenHax: Gameloft ARK discussion](http://zenhax.com/viewtopic.php@t=9173&start=20.html) - Forum thread discussing ARK format extraction, including Ice Age Adventures
- [ZenHax: Gameloft Jet Engine formats](https://zenhax.com/viewtopic.php@t=12634.html) - Forum thread on .TEXTS/.KEYS localization formats
