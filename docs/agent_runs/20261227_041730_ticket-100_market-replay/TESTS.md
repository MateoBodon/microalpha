# Test record

- The original validator accepted all 16 synthetic ledger faults after
  rehashing. The new verifier rejected all 16 and accepted the control.
- Additional challenges rejected 10 changed summary or metadata fields and
  two impossible p-values. Slash-formatted dates and both precision controls passed.
- Development and installed-wheel focused checks passed 61 tests each.
  The full local run on Python 3.12 passed 195 tests. One licensed-data
  test was excluded. Line coverage was 78.63%. Warnings remain.
- The first sparse run lacked inputs and could not scan every tracked
  file. After restoring the matching public files both the data policy
  and non-licensed tests passed.
- Both report generators reproduced the checked-in assets without a diff.
  The chart was identical with and without the optional reference input.
  The documentation built in strict mode. The reference digest is the
  public snapshot fingerprint, which was checked against the manifest.
- No hosted platform matrix or new market evaluation is claimed.
