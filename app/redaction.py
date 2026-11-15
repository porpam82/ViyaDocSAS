"""Redact recognized secret values from rendered source text."""
import re


def redact(text):
    text = re.sub(r'-----BEGIN [^-\n]*PRIVATE KEY-----.*?-----END [^-\n]*PRIVATE KEY-----', '[PRIVATE KEY REMOVED]', str(text), flags=re.S)
    text = re.sub(r'(?im)^(\s*[-\s]*(?:password|userPassword|clientSecret|client_secret|secretAccessKey|accessToken|refreshToken|token|privateKey|bindPassword)\s*[:=]).*$', r'\1 [REDACTED]', text)
    text = re.sub(r'(?i)(https?://)[^\s/@:]+:[^\s/@]+@', r'\1[REDACTED]@', text)
    return text
