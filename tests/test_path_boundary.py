import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def test_model_entrypoints_reject_outside_paths(monkeypatch):
    import server

    monkeypatch.setattr(server, "TRUSTED_ROOT", Path("/data1024"))
    result = server._run_design_tool(
        pdb_file="/etc/passwd",
        ss_file=None,
        output_file="/data1024/macromnex/tmp/rdesign_mcp/x.json",
        device=-1,
        temperature=0.5,
        apply_ss=False,
    )
    assert result["status"] == "error"
    assert "outside" in result["error"] or "PDB" in result["error"]


def test_output_path_is_confined(monkeypatch):
    import server

    monkeypatch.setattr(server, "TRUSTED_ROOT", Path("/data1024"))
    try:
        server._trusted_path("/root/outside.json")
    except ValueError:
        pass
    else:
        raise AssertionError("outside path was accepted")
