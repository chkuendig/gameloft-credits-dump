# Shark Dash - Credit Extraction

Reverse engineering documentation and scripts for extracting credits from Shark Dash.

**Game:** Shark Dash
**Publisher:** Gameloft
**Platform:** iOS
**Version:** 1.1.1
**Internal Codename:** BathWars / SHARKDASH_GOLD_110ac
**Binary:** [Shark_Dash_1.1.1_ios_6.0.ipa](https://archive.org/details/Shark_Dash_1.1.1_ios_6.0) (archive.org)

## Overview

Unlike Ice Age Adventures, Shark Dash stores its localization as plain text `.lang` files directly in the app bundle - no archive encryption to bypass.

## Package Structure

```
Payload/
└── SharkDash.app/
    ├── SharkDash              # ARM Mach-O executable (~10MB)
    ├── text/
    │   ├── texts_en.lang      # English localization
    │   ├── texts_fr.lang      # French localization
    │   └── ...                # Other languages
    ├── common.xcconfig        # Build config (shows "GameloftHAN" - Hanoi studio)
    └── [other assets...]
```

## Localization File Format (.lang)

### Structure
```
KEY#$#Value#$#KEY2#$#Value2#$#...
```

- **Delimiter**: `#$#` separates key-value pairs
- **Encoding**: UTF-8
- **Font codes**: Embedded formatting in values

### Font Codes
| Code | Meaning |
|------|---------|
| `#F23` | Header/title font style |
| `#F10` | Regular text font style |
| `#n` | Newline |

### Example
```
STR_ABOUT_HAN_061=#F23Producer#$#STR_ABOUT_HAN_062=#F10Christian Kuendig#n#$#
```

## Credit System

### Two Credit Sets

The binary contains two sets of credits from different development phases:

1. **STR_ABOUT_\*** (Barcelona studio) - Original release credits
2. **STR_ABOUT_HAN_\*** (Hanoi studio) - Extended credits with both teams for the relaunch in 2014. 

The Hanoi version is a superset: it includes all Barcelona studio credits plus the Hanoi Studio section. The two sets are alternatives selected via a state machine in the binary (state 3 = Hanoi, state 5 = Barcelona in the credit display function `FUN_00093250`). It's unclear why the original credits were left in the code / why this support was added.

### Credit Boundary Markers

| Marker | Purpose |
|--------|---------|
| `STR_ABOUT_START` | Start of Barcelona credits |
| `STR_ABOUT_END` | End of Barcelona credits |
| `STR_ABOUT_HAN_START` | Start of Hanoi Studio credits |
| `STR_ABOUT_HAN_END` | End of Hanoi Studio credits |

## Binary Analysis

### Executable Details
- **Format**: Mach-O ARM 32-bit (ARMv8)
- **MD5**: `b4a80411cfc89642c4b5f06199ebaffe`
- **SHA256**: `9a100669e7a8fd5f75bda33c5d843a52f25786936e1dc3c450e2e56def1cdd7a`

### String Lookup Function (`FUN_00519514`)

The localization system uses a boost::unordered hash table. The lookup function hashes the key using `toupper()` with multiplier 0x25 (37):

```c
// Simplified pseudocode of FUN_00519514 (string lookup)
char* lookup_string(const char *key) {
    // Hash the key: toupper each char, multiply-accumulate with 37
    uint32_t hash = 0;
    for (int i = 0; key[i]; i++) {
        hash = hash * 37 + toupper(key[i]);
    }

    // Look up in boost::unordered hash table
    bucket *b = hash_table[hash % num_buckets];
    while (b != NULL) {
        if (strcmp(b->key, key) == 0)
            return b->value;  // return the localized string
        b = b->next;
    }
    return NULL;
}
```

### Credit Display Function (`FUN_00093250`)

The credit display is a virtual function (called via vtable, 0 direct cross-references) controlled by a state machine. A constructor (`FUN_00091d9c`) sets up the screen object with one of 5 different state tables depending on the game context. Each state table defines a sequence of states the screen cycles through, and two of those states load credits:

```c
// Simplified pseudocode of FUN_00093250 (credit display)
void display_credits(int state) {
    switch (state) {
    case 3:  // Hanoi Studio credits (superset)
        start_key = lookup_string("STR_ABOUT_HAN_START");
        end_key   = lookup_string("STR_ABOUT_HAN_END");
        break;
    case 5:  // Barcelona credits (original)
        start_key = lookup_string("STR_ABOUT_START");
        end_key   = lookup_string("STR_ABOUT_END");
        break;
    }

    // Find the start/end indices in the string table
    int start_idx = find_index_in_table(start_key);
    int end_idx   = find_index_in_table(end_key);

    // Iterate through all credit entries between START and END
    for (int i = start_idx; i <= end_idx; i++) {
        char *value = table_entries[i].value;

        if (starts_with(value, "#F23"))
            render_as_header(strip_font_code(value));   // role title
        else if (starts_with(value, "#F10"))
            render_as_name(strip_font_code(value));     // person name
        // #n in values = newline separator
    }
}
```


## Reproducing

No external dependencies needed -- uses only Python 3 stdlib.

```bash
# 1. Download the IPA from archive.org
wget https://archive.org/download/Shark_Dash_1.1.1_ios_6.0/Shark_Dash_1.1.1_ios_6.0.ipa

# 2. Extract the English localization file from the IPA (an IPA is just a ZIP)
unzip -j Shark_Dash_1.1.1_ios_6.0.ipa "Payload/SharkDash.app/text/texts_en.lang" -d raw_data/

# 3. Run the extraction script (Hanoi Studio credits = superset with both teams)
python3 extract_credits.py raw_data/texts_en.lang credits.txt

# Or extract Barcelona-only credits
python3 extract_credits.py raw_data/texts_en.lang credits.txt --section=barcelona
```

## Output Files

| Path | Description |
|------|-------------|
| `raw_data/texts_en.lang` | Original English localization file from the IPA |
| `credits.txt` | Extracted credits (Hanoi version, 64 roles, 228 names) |