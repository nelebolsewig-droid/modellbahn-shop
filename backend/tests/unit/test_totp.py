"""RFC 6238 one-time codes of the second login factor."""

from datetime import UTC, datetime, timedelta

from modellbahn.platform import totp

# RFC 6238, appendix B: the SHA-1 secret "12345678901234567890", 8 digits there, 6 here.
RFC_SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def test_codes_match_the_rfc_test_vectors() -> None:
    assert totp.code_at(RFC_SECRET, 59 // 30) == "287082"
    assert totp.code_at(RFC_SECRET, 1111111109 // 30) == "081804"
    assert totp.code_at(RFC_SECRET, 2000000000 // 30) == "279037"


def test_a_code_counts_one_step_early_or_late_and_never_twice() -> None:
    now = datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)
    step = totp.time_step(now)
    code = totp.code_at(RFC_SECRET, step)
    assert totp.matching_step(RFC_SECRET, code, now) == step
    assert totp.matching_step(RFC_SECRET, code, now + timedelta(seconds=30)) == step
    assert totp.matching_step(RFC_SECRET, code, now + timedelta(seconds=90)) is None
    assert totp.matching_step(RFC_SECRET, code, now, after=step) is None
    assert totp.matching_step(RFC_SECRET, "12345", now) is None
    assert totp.matching_step(RFC_SECRET, "abcdef", now) is None


def test_a_new_secret_becomes_a_scannable_link() -> None:
    secret = totp.new_secret()
    assert totp.is_valid_secret(secret)
    assert not totp.is_valid_secret("not base32!")
    uri = totp.provisioning_uri(secret, account="chefin@example.org", issuer="adp-Modelle")
    assert uri.startswith("otpauth://totp/adp-Modelle%3Achefin%40example.org?secret=")
    assert totp.qr_svg(uri).startswith("<svg")
