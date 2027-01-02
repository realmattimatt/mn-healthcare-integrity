import re

SUFFIX_MAP = {
    r'\bSTREET\b': 'ST', r'\bAVENUE\b': 'AVE', r'\bROAD\b': 'RD',
    r'\bBOULEVARD\b': 'BLVD', r'\bDRIVE\b': 'DR', r'\bLANE\b': 'LN',
    r'\bHIGHWAY\b': 'HWY', r'\bPARKWAY\b': 'PKWY', r'\bTERRACE\b': 'TER',
    r'\bCIRCLE\b': 'CIR', r'\bCOURT\b': 'CT', r'\bPLACE\b': 'PL',
    r'\bTRAIL\b': 'TRL', r'\bSQUARE\b': 'SQ', r'\bLOOP\b': 'LOOP',
    r'\bALLEY\b': 'ALY', r'\bCROSSING\b': 'XING', r'\bPATH\b': 'PATH',
    r'\bRIDGE\b': 'RDG', r'\bVALLEY\b': 'VLY', r'\bHEIGHTS\b': 'HTS',
    r'\bPOINT\b': 'PT', r'\bPLAZA\b': 'PLZ', r'\bCENTER\b': 'CTR',
    r'\bPOST OFFICE BOX\b': 'PO BOX', r'\bP O BOX\b': 'PO BOX',
    r'\bSUITE\b': 'STE', r'\bAPARTMENT\b': 'APT', r'\bUNIT\b': 'STE',
    r'\bFLOOR\b': 'FL', r'\bBUILDING\b': 'BLDG',
    r'\bNORTH\b': 'N', r'\bSOUTH\b': 'S', r'\bEAST\b': 'E', r'\bWEST\b': 'W',
    r'\bNORTHEAST\b': 'NE', r'\bNORTHWEST\b': 'NW',
    r'\bSOUTHEAST\b': 'SE', r'\bSOUTHWEST\b': 'SW'
}

def normalize_name(name: str) -> str:
    if not name:
        return ""
    s = re.sub(r'[^A-Z0-9\s]', '', name.upper())
    s = re.sub(r'\b(LLC|INC|INCORPORATED|CORP|CORPORATION|LLP|PA|PC|LTD|CO|THE)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()

def normalize_address(addr1: str, addr2: str = "", zip5: str = "") -> str:
    raw = f"{addr1 or ''} {addr2 or ''}".upper()
    raw = re.sub(r'[^A-Z0-9\s]', ' ', raw)
    for pattern, replacement in SUFFIX_MAP.items():
        raw = re.sub(pattern, replacement, raw)
    clean_street = re.sub(r'\s+', ' ', raw).strip()
    z = (zip5 or "")[:5]
    return f"{clean_street}|{z}" if clean_street else ""
