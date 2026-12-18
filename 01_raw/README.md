# Raw Data Manifest (`01_raw/`)

- **Primary Raw File:** `paloalto_ev_sessions.csv` (exact untouched byte-for-byte copy of workspace root `../paloalto_ev_sessions.csv`)
- **Publisher / Source:** City of Palo Alto Open Data Portal — Electric Vehicle Charging Station Usage (July 2011 – December 2020)
- **File Size:** 85,061,386 bytes
- **SHA-256 Checksum:** `581A8F9D691DE407C7735D0B4C3EB1271F26FCB36AE87141C8263720386B9D69`
- **Immutability Policy:** Neither `../paloalto_ev_sessions.csv` nor `01_raw/paloalto_ev_sessions.csv` may ever be modified. `02_clean/01_load.py` and `run_all.py` programmatically verify this SHA-256 hash prior to executing any data processing.
