from blender_lab.blender_side.probe import probe


def test_probe_reports_blender_version_and_units() -> None:
    info = probe()
    assert info["blender_version"].startswith("5.3")
    assert info["unit_system"] in {"METRIC", "IMPERIAL", "NONE"}
    assert info["scale_length"] > 0
