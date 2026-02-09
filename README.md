# Credit Extraction for Gameloft Games

Tools and documentation for extracting game credits from delisted Gameloft mobile games via reverse engineering.

These games have been discontinued and can no longer be launched (they require backend servers that are offline). The credits were extracted by reverse engineering the game asset formats directly.

## Supported Games

### [Ice Age Adventures](IceAgeAdventures/)

- **Credits format:** Binary `.loc` localization files (UTF-16LE) + with lookup based on structure JSON.
- **Asset format:** Gameloft ARK archive (v1.6) with XXTEA encryption
- **Binary:** [ice_age_adventures_v1.3.0.10.xap on archive.org](https://archive.org/details/ice_age_adventures_v1.3.0.10)

### [Shark Dash](SharkDash/)

- **Credits format:** Key-value pairs with `#$#` delimiter and font formatting codes & hardcoded lookup in the binary.
- **Asset format:** Plain text `.lang` files in the app bundle
- **Binary:** [Shark_Dash_1.1.1_ios_6.0.ipa on archive.org](https://archive.org/details/Shark_Dash_1.1.1_ios_6.0)

## Quick Start

No external dependencies -- Python 3 stdlib only. Each game subfolder has its own `extract_credits.py` and a `raw_data/` folder with the already-extracted source files. To reproduce from scratch:

```bash
# Ice Age Adventures
cd IceAgeAdventures
wget https://archive.org/download/ice_age_adventures_v1.3.0.10/ice_age_adventures_v1.3.0.10.xap
unzip ice_age_adventures_v1.3.0.10.xap "data/0000_iaadata_dx.ark"
python3 extract_credits.py

# Shark Dash
cd SharkDash
wget https://archive.org/download/Shark_Dash_1.1.1_ios_6.0/Shark_Dash_1.1.1_ios_6.0.ipa
unzip -j Shark_Dash_1.1.1_ios_6.0.ipa "Payload/SharkDash.app/text/texts_en.lang" -d raw_data/
python3 extract_credits.py raw_data/texts_en.lang credits.txt
```

## Motivation

I recently discovered my [MobyGames profile](https://www.mobygames.com/person/714265/christian-kuendig/) was missing credits for games I worked on. Since the games are delisted and can't be launched anymore, I had to reverse engineer the asset formats to extract the credits directly. For the full story of how these binaries were found and the credits extracted, see the accompanying blog post: [Extracting Credit Information from Delisted Mobile Games](https://christian.kuendig.info/posts/2026-02-extracting-game-credits/). 

## License

This documentation and the extraction scripts are provided for educational and archival purposes. Ice Age Adventures is (c) Gameloft 2015. Shark Dash is (c) Gameloft 2014.
