import logging
import re
import sys
from typing import Set

class SensitiveDataFilter(logging.Filter):
    """Filters out API keys, tokens, and credentials from application logs."""
    
    PATTERNS = [
        re.compile(r'(?i)(key|secret|token|password|auth|bearer)[\s:=]+([a-zA-Z0-9_\-\.]{8,})'),
        re.compile(r'xi-api-key[\s:=]+([a-zA-Z0-9_\-]{8,})'),
    ]

    def __init__(self, sensitive_strings: Set[str] = None):
        super().__init__()
        self.sensitive_strings = {s for s in (sensitive_strings or set()) if s and len(s) >= 4}

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            msg = record.msg
            # Redact known sensitive strings
            for secret in self.sensitive_strings:
                if secret in msg:
                    msg = msg.replace(secret, "[REDACTED]")
            # Redact regex patterns
            for pat in self.PATTERNS:
                msg = pat.sub(r'\1: [REDACTED]', msg)
            record.msg = msg
        return True


def setup_logging(log_level: str = "INFO", sensitive_secrets: Set[str] = None) -> logging.Logger:
    logger = logging.getLogger("mimic")
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Avoid duplicate handlers
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        formatter = logging.Formatter(
            fmt="%(asctime)s [%(levelname)s] %(name)s (%(module)s:%(lineno)d): %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        handler.addFilter(SensitiveDataFilter(sensitive_secrets))
        logger.addHandler(handler)
        
    return logger
