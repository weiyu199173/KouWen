"""Prepare the same settings integration test against fixed alpha.2 public packages.

The alpha.1 helper, all existing plugin source, and its ordinary package stay
unchanged. Archives are separately acquired and all checked by the existing
offline verifier; this is not an installed Desktop or AppImage identity proof.
"""
from pathlib import Path
import runpy

PINS={
    "@deepseek-ai/cordis": ("4.2.2-alpha.4", "B/Oypf4zVn3ZtrO3eOFieBQVOSJZChxod6QObfh6p8PtQ9Y5g+zDMyP0oGgk1k7mXWGdhknu6hjYfPrVv8EyBA=="),
    "@deepseek-ai/cosmokit": ("1.10.2-alpha.4", "qbIdoe7sFlow4Yue9bxYR8O5w7YDvFe4c4KwVCwzZP6eRMQpPBB6bIYzl2utvuLJ6zzeoX9ua2trx/+bkkc19g=="),
    "@deepseek-ai/schemastery": ("3.20.2-alpha.4", "gVP7mtT/PL0NWSErEzDioQDGn6vEEFqBlXQQ9yOcvnKnfGemJfbemjXqaQq4OWG9Mj0v7JaULi9S0jIYxlQrZg=="),
    "@deepseek-ai/cordis-plugin-loader": ("1.2.2-alpha.4", "9AIDjn1WbF29Mj4hwc1smFJ1XpaUPDPaP/cOtpOlDfeBEC5o5zzfv/dA/vf1baI7P5/YiU8NUa283F7hFdmOrg=="),
    "@deepseek-ai/dsh-settings": ("0.4.0-alpha.2", "qHDrbkfwXFjZ2zIs4bOQOLj6rTMuiZDIPPgn5IYt6svz0UCkcOFgRiCRy57N16zpBgA6kVLRUQNOZakXl5iiGg=="),
    "@deepseek-ai/dsh-client-ui-settings": ("0.4.0-alpha.2", "nO07aG3m2BLW119g024i66W05Uv/7Ml1wxiGYgxWNgdFuj2Jj1vwqhdvKXavT9GZLINE+yQN8oHuLr0SFMtOEw=="),
    "@deepseek-ai/dsh-client-store": ("0.4.0-alpha.2", "9LK8i81+28596xVzrbHPWucEhdgdjFHwOZ3SvRSDxv/Ki8B4KWw8qShLEjPQVbBspdoPh6frhlhMSV7hYnpSmQ=="),
    "zustand": ("4.5.7", "CHOUy7mu3lbD6o6LJLfllpjkzhHXSBlX8B9+qPddUsIfeF5S/UZ5q0kmCsnRqT1UHFQZchNFDDzMbQsuesHWlw=="),
    "immer": ("10.1.1", "s2MPrmjovJcoMaHtx6K11Ra7oD05NT97w1IC5zpMkT6Atjr7H8LjaDd81iIxUYpMKSRRNMJE703M1Fhr/TctHw=="),
    "yaml": ("2.8.1", "lcYcMxX2PO9XMGvAJkJ3OsNMw+/7FKes7/hgerGUYWIoWu5j/+YQqcZr5JnPZWzOsEBgMbSbiSTn/dv/69Mkpw=="),
}

if __name__=="__main__":
    # Reuse the original offline verifier and the original actual integration
    # test, rather than relaxing archive rules or forking the behavior test.
    old=runpy.run_path(str(Path(__file__).with_name("prepare-official-alpha1.py")))
    verifier=old["main"]
    verifier.__globals__["PINS"]=PINS
    verifier()
