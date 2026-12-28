# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 George Saliba <george.saliba@salitronic.com>
"""Offline compatibility guards; native SDK binding still needs Altium tests."""
from pathlib import Path
import re
import pytest
from tests.pascal_source import functions, strip_comments

ROOT = Path(__file__).resolve().parents[1] / "scripts/altium"
MEMBER = re.compile(r"\.(SolderMaskBottomExpansion|UseSeparateExpansions|SolderMaskExpansionFromHoleEdge)\b")
# Inventory is intentional: new readers/writers must choose a safe capability path.
INVENTORY = {
    "Library.pas": {"Lib_SetViaProperties": (11, 12), "MaskBottomMM": (1, 1),
        "MaskSeparate": (1, 1), "Lib_GetPadGeometry": (3, 3),
        "ApplyPadEdit": (6, 1), "PadEditJson": (1, 1),
        "ApplyViaMaskOp": (8, 1), "LibViaDetailJson": (1, 1)},
    "RowsPadVia.pas": {"RowsPVViaMask": (2, 1), "RowsPVPadCache": (2, 1),
        "RowsPVViaApply": (3, 1), "RowsPVPadApply": (6, 1), "RowsPVPadLine": (3, 1)},
    "PCBGeneric.pas": {"PCBGetMask": (3, 1), "PCBSetMask": (3, 1)},
    "PCB.pas": {"PCB_GetPadProperties": (2, 2),
        "PCB_SetViaSoldermaskRelief": (4, 1), "LmMaskJson": (3, 2)},
}

def source(name):
    return strip_comments((ROOT / name).read_text(encoding="utf-8"))

def test_every_unit_using_advanced_masks_is_covered():
    assert {p.name for p in ROOT.glob("*.pas")
            if p.name != "Altium_MCP.pas" and MEMBER.search(source(p.name))} == set(INVENTORY)


def check_inventory(filename, text):
    bodies = functions(text)
    found = {name: (len(MEMBER.findall(body)), body.count("PadAdvancedMaskSupported(0)"))
             for name, body in bodies.items() if MEMBER.search(body)}
    assert found == INVENTORY[filename]
    for name in found:
        body = bodies[name]
        assert body.index("PadAdvancedMaskSupported(0)") < MEMBER.search(body).start()
        assert not re.search(r"PadAdvancedMaskSupported\(0\)\s+(?:And|Or)", body)

@pytest.mark.parametrize("filename", INVENTORY)
def test_all_advanced_member_paths_are_guarded(filename):
    check_inventory(filename, source(filename))

@pytest.mark.parametrize("filename", INVENTORY)
def test_removing_each_version_gate_is_detected(filename):
    text = source(filename)
    gates = list(re.finditer(r"PadAdvancedMaskSupported\(0\)", text))
    assert gates
    covered = 0
    for gate in gates:
        broken = text[:gate.start()] + "True" + text[gate.end():]
        # Entry checks outside a member-containing routine have separate tests.
        try:
            check_inventory(filename, broken)
        except AssertionError:
            covered += 1
    assert covered == sum(count for _, count in INVENTORY[filename].values())

@pytest.mark.parametrize("name, field", [
    ("Lib_SetViaProperties", "ExtractJsonValue(Params,"),
    ("Lib_AddFootprintVias", "GetBatchField(Op,"),
    ("PadEditProblem", "PadArg(Src, IsOp,"),
])
def test_library_preflight_rejects_explicit_advanced_requests(name, field):
    body = functions(source("Library.pas"))[name]
    pre = body.split("PcbBeginEdit(0)", 1)[0]
    pre = pre[pre.index("If Not PadAdvancedMaskSupported(0) Then"):]
    assert "'UNSUPPORTED_VERSION'" in pre
    for key in ("mask_bottom_expansion", "mask_separate", "mask_from_hole_edge"):
        assert field + " '" + key + "') <> ''" in pre
    assert pre.index("'UNSUPPORTED_VERSION'") < pre.index("Exit;")


@pytest.mark.parametrize("name", ["Lib_SetPadProperties", "Lib_SetPadGeometry"])
def test_both_pad_entry_points_preflight_before_writing(name):
    body = functions(source("Library.pas"))[name]
    preflight = body.index("PadEditProblem(")
    mutation = body.index("PcbBeginEdit(0)")
    assert preflight < mutation
    assert "BuildErrorResponse(RequestId, Code," in body[preflight:mutation]
    assert "Exit;" in body[preflight:mutation]


def test_generic_rejects_mixed_set_before_walk():
    text = source("PCBGeneric.pas")
    pre = text[text.index("If SetStr <> '' Then", text.index("Function UnresolvedLayerAssignment")):]
    pre = pre[:pre.index("JsonItems := ProcessPCBBoardObjects")]
    assert "BadCond := UnsupportedPCBMaskAssignment(SetStr, NoFillMask);" in pre
    assert "Pos('SolderMask" not in pre
    assert "'UNSUPPORTED_VERSION'" in pre
    assert "Exit;" in pre


def test_legacy_top_values_remain_available_and_unknown_reads_are_null():
    bodies = functions(source("Library.pas"))
    for name in ("MaskBottomMM", "MaskSeparate"):
        assert "Result := 'null';" in bodies[name]
        assert "If Not PadAdvancedMaskSupported(0) Then Exit;" in bodies[name]
    for name in ("Lib_SetViaProperties", "PadEditProblem"):
        pre = bodies[name].split("'UNSUPPORTED_VERSION'", 1)[0]
        assert "'mask_expansion'" not in pre
    for name in ("PCBGetMask", "PCBSetMask"):
        body = functions(source("PCBGeneric.pas"))[name]
        assert "PropName = 'SolderMaskExpansion'" not in body[:body.index("Exit;")]


def test_via_writes_use_ad25_verified_typed_interface():
    library = functions(source("Library.pas"))["Lib_SetViaProperties"]
    assert "FoundPad := Found;" in library
    assert "MaskPrim := FoundPad;" in library
    assert "MaskPrim.SolderMaskExpansionFromHoleEdge :=" in library
    pcb = functions(source("PCB.pas"))["PCB_SetViaSoldermaskRelief"]
    assert "MaskPad := Via;" in pcb
    assert "MaskPrim := MaskPad;" in pcb
    assert "MaskPrim.SolderMaskExpansionFromHoleEdge :=" in pcb
    assert pcb.index("'UNSUPPORTED_VERSION'") < pcb.index("PcbBeginEdit(0)")


def test_preflight_parses_the_same_exact_keys_as_the_setter():
    bodies = functions(source("PCBGeneric.pas"))
    helper = bodies["UnsupportedPCBMaskAssignment"]
    setter = bodies["ApplySetPropertiesPCB"]
    # Require the production parser, not a substring approximation. Values
    # after the first equals sign never participate in the name comparison.
    start = "Remaining := SetStr;"
    end = "PropName := Copy(Assignment, 1, EqPos - 1);"
    def parser(body):
        return re.sub(r"\s+", " ", body[body.index(start):body.index(end) + len(end)])
    assert parser(helper) == parser(setter)
    keys = re.findall(r"PropName = '([^']+)'", helper)
    assert keys == ["SolderMaskBottomExpansion", "SolderMaskSeparate", "SolderMaskFromHoleEdge"]
    assert "If Not PadAdvancedMaskSupported(0) Then" in helper
    assert "If UnsupportedPasteMaskProperty(PropName) Or (NoFillMask And FillMaskProperty(PropName)) Then" in helper
    assert helper.count("Result := PropName;") == 2
    assert helper.count("Pos(") == 2


def test_pascal_exact_key_preflight_behavior(tmp_path):
    # Compile the actual extracted function when FPC is installed. No Altium
    # API or board is needed. Source-contract coverage above always runs.
    import shutil
    import subprocess
    compiler = shutil.which("fpc")
    if not compiler:
        pytest.skip("Free Pascal is not installed; exact parser source contract still checked")
    cases = [("Text=SolderMaskSeparate=true", False),
             ("Text=SolderMaskBottomExpansion=3", False),
             ("Text=SolderMaskFromHoleEdge=false", False),
             ("Text=x|SolderMaskSeparate=false", True),
             ("SolderMaskBottomExpansion=0|Text=x", True),
             ("SolderMaskFromHoleEdge=false", True),
             ("SolderMaskSeparate", False),
             ("Text=a=b|SolderMaskExpansion=3", False),
             ("|SolderMaskSeparate=|", True), ("", False)]
    cases += [("Name=PasteMaskEnabled=false", False), ("PasteMaskExpansionMode=1", False),
              ("X=3|PasteMaskUsePercent=false", True), ("PasteMaskPercent=0|Y=1", True),
              ("PasteMaskEnabled=true", True)]
    bodies = functions(source("PCBGeneric.pas"))
    program = """program maskkeys;
{$mode delphi}
function AltiumVersionCode(Dummy: Integer): Integer; begin Result := 2104; end;
function PadAdvancedMaskSupported(Dummy: Integer): Boolean; begin Result := False; end;
"""
    program += functions(source("Library.pas"))["FillMaskProperty"] + "\n"
    program += bodies["UnsupportedPasteMaskProperty"] + "\n"
    program += bodies["UnsupportedPCBMaskAssignment"] + "\nbegin\n"
    for value, _ in cases:
        program += f"WriteLn(Ord(UnsupportedPCBMaskAssignment('{value}', False) <> ''));\n"
    program += "end.\n"
    path = tmp_path / "maskkeys.pas"
    path.write_text(program, encoding="utf-8")
    subprocess.run([compiler, str(path)], cwd=tmp_path, check=True, capture_output=True, text=True)
    exe = tmp_path / ("maskkeys.exe" if __import__("os").name == "nt" else "maskkeys")
    result = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
    assert [int(x) for x in result.stdout.splitlines()] == [int(want) for _, want in cases]


def test_paste_controls_are_guarded_independently_of_expansion_modes():
    bodies = functions(source("PCBGeneric.pas"))
    gate = bodies["UnsupportedPasteMaskProperty"]
    assert set(re.findall(r"PropName = '([^']+)'", gate)) == {
        "PasteMaskUsePercent", "PasteMaskPercent", "PasteMaskEnabled"}
    assert "AltiumVersionCode(0) < 2200" in gate
    assert "PadAdvancedMaskSupported" not in gate
    for name in ("PCBGetExtra", "PCBSetExtra"):
        body = bodies[name]
        guard = body.index("If UnsupportedPasteMaskProperty(PropName) Then")
        members = re.findall(r"(?:Pad|Via)\.PasteMask(?:UsePercent|Percent|Enabled)\b", body)
        assert len(members) == 6
        assert all(guard < body.index(member) for member in members)
        before_access = body[guard:body.index(members[0])]
        assert "Exit;" in before_access
        if name == "PCBGetExtra":
            assert "Result := 'null';" in before_access
        else:
            assert body.index("Result := -1;") < guard


def test_unavailable_paste_filter_cannot_match_by_negation():
    bodies = functions(source("PCBGeneric.pas"))
    check = bodies["InvalidPCBFilterProperty"]
    assert "FilterOpPos(Condition)" in check
    assert "UnsupportedPasteMaskProperty(PropName)" in check
    entry = bodies["ProcessActivePCBDoc"]
    pre = entry[entry.index("InvalidPCBFilterProperty(FilterStr, NoFillMask)"):entry.index("ProcessPCBBoardObjects(")]
    assert "UnsupportedPasteMaskProperty(BadCond)" in pre
    assert "'UNSUPPORTED_VERSION'" in pre[:pre.index("'UNKNOWN_PROPERTY'")]


def test_layout_bottom_is_unknown_until_capability_has_been_checked():
    body = functions(source("PCB.pas"))["LmMaskJson"]
    known = body.index("Bottom := Cache.SolderMaskExpansion;")
    guard = body.rindex("If PadAdvancedMaskSupported(0) Then", 0, known)
    assert "Manual := '[' + IntToStr(Cache.SolderMaskExpansion) + ',null]';" in body[:guard]
    assert re.search(r"If PadAdvancedMaskSupported\(0\) Then\s+Begin\s+Bottom :=", body)



@pytest.mark.parametrize("entry, fields, first_access", [
    ("RowsPVLibRead", "CF, True", "RowsOpenPcbLib("),
    ("RowsPVPcbRead", "CF, True", "RowsFocusedBoard("),
    ("RowsPVLibWrite", "Keys, False", "RowsOpenPcbLib("),
    ("RowsPVPcbWrite", "Keys, False", "RowsFocusedBoard("),
])
def test_rows_reject_unavailable_filters_guards_and_writes_before_access(entry, fields, first_access):
    bodies = functions(source("RowsPadVia.pas"))
    check = bodies["RowsPVMaskProblem"]
    assert "RowsCol(Fields, I)" in check and "Copy(Key, 1, 1) = '?'" in check
    assert "PadAdvancedMaskSupported(0)" in check and "PadPasteFlagSupported(0)" in check
    for field in ("mask_bottom", "mask_separate", "mask_from_hole_edge", "paste_top_enabled"):
        assert f"Key = '{field}'" in check
    body = bodies[entry]
    pre = body[body.index(f"RowsPVMaskProblem({fields})"):body.index(first_access)]
    assert "'UNSUPPORTED_VERSION'" in pre and "Exit;" in pre


def test_rows_use_the_typed_mask_route_and_guard_implicit_bottom_writes():
    bodies = functions(source("RowsPadVia.pas"))
    for obj in ("Via", "Pad"):
        getter = bodies[f"RowsPV{obj}Get"]
        assert f"PCBGetMask({obj}, 'SolderMaskFromHoleEdge')" in getter
        assert "And (V = 'null') Then V := '';" in getter
    via = bodies["RowsPVViaApply"]
    assert "PCBSetMask(Via, 'SolderMaskFromHoleEdge', Edge)" in via
    assert "If (MaskBotS = '') And AdvancedMask Then" in via
    assert "If AdvancedMask Then Cache.SolderMaskBottomExpansion" in bodies["RowsPVPadApply"]
    line = bodies["RowsPVPadLine"]
    assert line.index("If Not PadAdvancedMaskSupported(0) Then Exit;") < line.index("Pad.Layer")


def test_ad21_opening_shapes_and_fill_masks_do_not_resolve_new_members():
    bodies = functions(source("Library.pas"))
    for name, access in (
        ("PadOpeningShapeName", "Pad.StackShapeOnLayer"),
        ("FillMaskRead", "FillMaskModeOf("),
        ("FillMaskWrite", "FillMaskSetPasteOn("),
        ("FillMaskFieldsJson", "FillMaskModeOf("),
        ("Lib_SetFootprintMask", "PcbBeginEdit("),
    ):
        pre = bodies[name].split(access)[0]
        assert access in bodies[name] and "Exit;" in pre[pre.index("AltiumVersionCode(0) < 2200"):]
    problem = bodies["PadEditProblem"]
    for key in ("mask_shape", "paste_shape"):
        assert "'UNSUPPORTED_VERSION'" in problem[problem.index(f"PadArg(Src, IsOp, '{key}')"):]
    generic = functions(source("PCBGeneric.pas"))
    for name in ("UnsupportedPCBMaskAssignment", "InvalidPCBFilterProperty"):
        assert "NoFillMask And FillMaskProperty(PropName)" in generic[name]
    assert "NoFillMask := AltiumVersionCode(0) < 2200" in generic["ProcessActivePCBDoc"]
