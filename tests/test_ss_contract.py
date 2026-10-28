from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_pdb_with_ss_marks_constraint_enabled():
    from lib.rdesign_core import load_secondary_structure, parse_pdb_entry
    from pathlib import Path
    ss = Path("/data1024/macromnex/evidence/rdesign_mcp/fix/sample-correlated.ss")
    if not ss.is_file():
        return
    text = load_secondary_structure(ss)
    entry = parse_pdb_entry(ROOT / "examples/data/sample.pdb", text)
    assert len(entry["ss"]) == len(entry["seq"])
    assert entry["ss"].count("(") == 1
