import re


def sanitize_filename(name: str) -> str:
    """Remove characters unsafe for filenames. Returns 'unknown' if result is empty."""
    safe = re.sub(r'[^\w\s\-]', '', name, flags=re.UNICODE).strip()
    safe = re.sub(r'\s+', ' ', safe)
    return safe or "unknown"
