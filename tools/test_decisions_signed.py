# @rule VER-5
"""tools/test_decisions_signed.py - a DECISIONS entry is a decision only with Ken's signature (VER-5).

docs/spec/DECISIONS.md is the single decision log and Ken alone signs (VER-5, D-017); a change to it
is a PR touching docs/spec/ that Ken signs (docs/spec/README.md).  This test fails when the log is
changed without a "Signed: Ken" on the changed entry: every entry's line is hashed as it stood at
the move into the repo (BASELINE below - all 39 entries of D-001..D-039, each signed by Ken), and
an entry whose line differs from its baseline - or a new entry - must carry a signature naming Ken
in its signed cell; an entry may also not be dropped (the log is single: a superseded decision is a
new signed entry, as D-027 supersedes D-002's window - it does not delete it).  An unchanged entry
keeps its signature and passes.

    python -m unittest tools.test_decisions_signed -v
"""
import hashlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DECISIONS_PATH = ROOT / "docs" / "spec" / "DECISIONS.md"

_ENTRY_RE = re.compile(r"^\|\s*(D-\d+)\s*\|")

# entry id -> sha256 of its line as it stood at the move into the repo (docs/spec/, step 1 of
# PLAN-spec-docs-in-repo); every entry below is signed by Ken - the file's own rule: proposed
# amendments live on a sign-off list and "are not entries until signed" (DECISIONS.md's header).
BASELINE = {
    "D-001": "d00ccd62b5d5d725fb58716e60741f5ffbacfebbfd876e24651a2e8c85eee7f6",
    "D-002": "efb71378aa5915fd2a1b206e0c475c54399c59fa04dbe0eb4188a8eccc7163f2",
    "D-003": "65793ea2e7f1edcad817568cf6b790f2a989f328e5600a87ff9304ff5519c92e",
    "D-004": "74cd2d5f45f4c3455d27fb899f7d14d45445e49f14c7bf06409b46027f87ad04",
    "D-005": "1b067a38e6ecabc728a5e390f186546ceed3a57ab80b63dc84eebb62af17abe5",
    "D-006": "8e93c37998892d8b1c573075b6950ec611c085e185a8cb18ee575f307cdf21d7",
    "D-007": "04c8ac42d96b8bcbbd2a9de18dce8eb9b02bfd85a7fbf868df92bd452f48ee9d",
    "D-008": "fb13d06d168ffc7bbc63f740f4d991e1ef9c7a5ae5546200fe24d1aea243bfae",
    "D-009": "b2f1bb96fbe19b1e0dd0dfd80b9c28d3b332f7b1a921238e4b8b4b90085479bf",
    "D-010": "3b5d6ff0311ba226cfbaafddc9c68f5bd1627d23dd9cbf240ff6dc9617d4dcd8",
    "D-011": "ebdfd31899d015b2b8d4ce2d87043863f00e27fe3f0a067f46a4429ae97f67fa",
    "D-012": "6a863d7dff2584b33ca0bc1993d7aa8b792ba2078915a4ab5b2a3606135a4ee4",
    "D-013": "0451ab6da7200d847fa89d921be99638cef186555447418daf37a76a3b46b466",
    "D-014": "800c7da1f976282af7a150519116160f19d31f2cf68508d9d31b7891194365f6",
    "D-015": "093062610df392c96887371b922219740ba7ae0d3bf52d264bf10a73b57da92e",
    "D-016": "350438f55f6a1f6143e3f04ed9c786b3419a413b8b88b54fb71da9f5a0a149fd",
    "D-017": "6e1d05eb046713f3e9452fec3946058c4d6f1e2da05570c2aeceedc3b2112c82",
    "D-018": "926e040ab3fc68df560520c9412dc101f2e97b336248f4d3880963f40f5a0805",
    "D-019": "5d6f0caf9ed48d8b957a0b6144426d872c6f682414799fd23e6883d6dfd882e1",
    "D-020": "daca39c66cdb49c817c92bcd2515160337beaa094a6fa244636eff39f296358e",
    "D-021": "8e5bf91845878c80a63b4f2d8581f086cfff5ab9265d3c854f317159fcd645f4",
    "D-022": "a51695b4d000ff76b1f88f677cd9e3efdacbf684843628983398d6d95fd00750",
    "D-023": "e87359706c29836d55fa334a1e5149cd81ec4a01622836dfe7b59eb6dd136747",
    "D-024": "468152892de5012f91347464b72964a465aa8dfe3d3a9bf3b4ea2290f5e4815b",
    "D-025": "0f95acf96719222c0738a19dd31cdbcb11ad7aabac969251fb01d0e8ad7d1ab7",
    "D-026": "2ac0144ae84d36f28c2d536170afe9dad759dda30bb09f6d1cb405da5f3a9b60",
    "D-027": "26687a0f004b159688c546220f9927ae0de10f99c346f1ae8035bdf153b9d3d4",
    "D-028": "170173a353ead5efb85fe97f3e4ebf0d74c6de290cebd63cfe2e0da3c115eb4b",
    "D-029": "4ef4713869a89d17d53d47d7bc4569ead6ff18e844186ff9abd8de7ef33f2d47",
    "D-030": "a83828c8ab0a3fec5f586f8fd30eebddee09228e8baf9eadf5d4ecba2c9883d1",
    "D-031": "3aec30d89ca5e2678b387e9aa87b05c2049dcd2300a1257a902b0d80d1915485",
    "D-032": "831c090527acd8430cf734b044d67b0c2edabb90cb5b2c805ab72d2240dab95a",
    "D-033": "f3f688f700326631966d22fac714cdc3ad2a54354dcc6531ac37ebd47b7956ed",
    "D-034": "67c067de56b74ba584a9aeabcd630be82954a3188ed472006e979862ff160c80",
    "D-035": "7509c0e31ed9cb9743c7676e4aa3a46b1e865967238c293b28deb9c3835c3cf4",
    "D-036": "7e3bd1913e84dcb17ca317699d0b81dce69885b31e20e31cf069a89c9204ab79",
    "D-037": "824eed9ec080eb5093cdef7e64e385f6abdc118e1b9aa3642ccbdd8555bc98c1",
    "D-038": "5c8b4c89376dc8d47d70c7db3916c830139e5d5f5ad3c406228e6c71a9ab4bc7",
    "D-039": "eb4ea12c37b0a2be47fdfb69f35aa08e161b793bab70e7a8e9483713ab32eb7c",
}


def _digest(line):
    return hashlib.sha256(line.encode("utf-8")).hexdigest()


def parse_entries(text):
    """entry id -> line text for every `| D-001 | ... |` row of a DECISIONS file, in document order."""
    entries = {}
    for line in text.splitlines():
        m = _ENTRY_RE.match(line)
        if m:
            entries[m.group(1)] = line.strip()
    return entries


def signed_by_ken(line):
    """The entry's signed cell (its last cell) names Ken - the log's table form of 'Signed: Ken'."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return bool(cells) and "Ken" in cells[-1]


def check(text, baseline=None):
    """(failures, entries) for a DECISIONS file's text: an entry that changed from its baseline -
    or is new - must be signed by Ken, and a baseline entry may not be dropped."""
    baseline = BASELINE if baseline is None else baseline
    entries = parse_entries(text)
    failures = []
    for did, line in entries.items():
        old = baseline.get(did)
        if old is not None and _digest(old) == _digest(line):
            continue                                    # (unchanged since the move: its signature stands)
        if not signed_by_ken(line):
            failures.append("%s: changed or new but its signed cell names no Ken - a decision needs "
                            "Ken's signature (VER-5); sign the changed entry in this PR or drop the "
                            "change" % did)
    for did in sorted(baseline):
        if did not in entries:
            failures.append("%s: the entry is gone - DECISIONS.md is the single log (D-017): a "
                            "superseded decision is a new signed entry, not a deletion" % did)
    return failures, entries


class RealLogTests(unittest.TestCase):
    def test_the_log_passes(self):
        failures, entries = check(DECISIONS_PATH.read_text(encoding="utf-8"))
        self.assertEqual(failures, [])
        self.assertEqual(len(entries), len(BASELINE))    # (D-001..D-039, none dropped)

    def test_every_entry_is_signed_by_ken(self):
        # (the baseline's own premise: every entry of the log carries Ken's signature)
        for did, line in parse_entries(DECISIONS_PATH.read_text(encoding="utf-8")).items():
            self.assertTrue(signed_by_ken(line), "%s: not signed by Ken" % did)


ROW = "| D-001 | 2026-12-15 | CTX-1 | a claim | a reason | %s |"
CHANGED = "| D-001 | 2026-12-15 | CTX-1 | a changed claim | a reason | %s |"
NEW = "| D-040 | 2026-12-16 | MEM-9 | a new claim | a reason | %s |"
BASE = {"D-001": ROW % "Ken"}


class CheckTests(unittest.TestCase):
    def test_unchanged_entry_passes(self):
        failures, _ = check(ROW % "Ken", baseline=BASE)
        self.assertEqual(failures, [])

    def test_changed_entry_without_a_signature_fails(self):
        failures, _ = check(CHANGED % "", baseline=BASE)
        self.assertEqual(len(failures), 1)
        self.assertIn("D-001", failures[0])
        self.assertIn("Ken", failures[0])

    def test_changed_entry_signed_passes(self):
        failures, _ = check(CHANGED % "Ken", baseline=BASE)
        self.assertEqual(failures, [])

    def test_new_entry_without_a_signature_fails(self):
        failures, _ = check("\n".join([ROW % "Ken", NEW % ""]), baseline=BASE)
        self.assertEqual(len(failures), 1)
        self.assertIn("D-040", failures[0])

    def test_new_entry_signed_passes(self):
        failures, _ = check("\n".join([ROW % "Ken", NEW % "Ken"]), baseline=BASE)
        self.assertEqual(failures, [])

    def test_dropped_entry_fails(self):
        failures, _ = check("", baseline=BASE)
        self.assertEqual(len(failures), 1)
        self.assertIn("D-001", failures[0])
        self.assertIn("single log", failures[0])


if __name__ == "__main__":
    unittest.main()