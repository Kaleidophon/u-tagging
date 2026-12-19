"""
Reading the API keys and local settings kept in secret.py, which git ignores.

It lives apart from src/client.py, which uses the keys, because src/emissions.py needs
the settings too, and src/client.py imports src/emissions.py.
"""

# STD
from typing import Dict


def import_secrets() -> Dict[str, str]:
    """Read every name secret.py defines: the API keys and local settings.

    Returns
    -------
    Dict[str, str]
        The names secret.py defines, with their values.
    """
    # secret.py is read only when asked for, since it is kept out of the repository and
    # a run that needs no key must not fail for want of it
    try:
        import secret

        secrets = dict(secret.__dict__)

    except ImportError:
        raise FileNotFoundError(
            "Wanted to import secrets, but secret.py was not found."
        )

    return secrets
