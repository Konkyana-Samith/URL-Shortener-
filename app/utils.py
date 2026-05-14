"""
utils.py — Base62 encoding for short code generation

Why Base62?
  - Characters used: 0-9, a-z, A-Z  (62 total)
  - 6 characters → 62^6 = ~56 billion unique codes
  - No special characters, so codes are URL-safe without percent-encoding
  - Human-readable and easy to type

Interview talking point — "Why not MD5 truncation?":
  MD5 is a hash function. Taking the first 6 characters of a hash gives
  roughly 16^6 = 16 million possibilities (hex only uses 0-9, a-f).
  That's 3500x fewer codes than Base62 for the same length.
  More importantly, MD5 truncation has higher collision probability because
  you're discarding most of the hash's entropy. With Base62 + a random
  integer, we control the ID space explicitly.

How it works:
  1. Generate a random integer in a large range.
  2. Convert that integer to Base62 (like converting decimal to binary,
     but using 62 as the base instead of 2).
  3. Pad to 6 characters for consistent URL length.
"""

import random
import string

# The alphabet: digits first, then lowercase, then uppercase.
# Order matters for the encoding — it's our "digit" set.
BASE62_ALPHABET = string.digits + string.ascii_lowercase + string.ascii_uppercase
# = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

SHORT_CODE_LENGTH = 6


def encode_base62(number: int) -> str:
    """
    Convert a non-negative integer to a Base62 string.

    Algorithm (same as any base conversion):
      Repeatedly divide by 62 and collect remainders.
      Each remainder is an index into BASE62_ALPHABET.
      Remainders are collected in reverse order (least significant first),
      so we reverse the result at the end.

    Example: encode_base62(3844)
      3844 // 62 = 62, remainder 0  → '0'
       62  // 62 =  1, remainder 0  → '0'
        1  // 62 =  0, remainder 1  → '1'
      Reversed: '100'  (which is 1*62^2 + 0*62 + 0 = 3844 ✓)
    """
    if number == 0:
        return BASE62_ALPHABET[0]

    digits = []
    while number > 0:
        remainder = number % 62
        digits.append(BASE62_ALPHABET[remainder])
        number //= 62

    return "".join(reversed(digits))


def generate_short_code() -> str:
    """
    Generate a random 6-character Base62 short code.

    Strategy:
      Pick a random integer in [0, 62^6 - 1], encode it to Base62,
      then left-pad with '0' to ensure exactly 6 characters.

    Why random instead of sequential IDs?
      Sequential IDs are predictable — a user could enumerate all your links.
      Random codes make enumeration impractical (~56 billion possibilities).

    Collision handling (done in main.py):
      If the generated code already exists in the DB, we retry.
      At low fill rates (<1% of 56 billion), the probability of needing
      a retry is negligible.
    """
    max_value = 62**SHORT_CODE_LENGTH - 1
    random_int = random.randint(0, max_value)
    code = encode_base62(random_int)
    return code.zfill(SHORT_CODE_LENGTH)  # left-pad with '0' if shorter than 6


def is_valid_url(url: str) -> bool:
    """
    Basic URL sanity check (Pydantic handles the main validation,
    this is a belt-and-suspenders check for edge cases).
    """
    return url.startswith("http://") or url.startswith("https://")
