# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 George Saliba <george.saliba@salitronic.com>
"""All custom shape resolvers are gated, including board/generic readers.

Source mutation tests prove removal of each gate is caught. Native Altium
validation remains necessary: Python cannot emulate SDK identifier binding.
"""
from pathlib import Path
import re

import pytest

from tests.pascal_source import functions, strip_comments

ROOT = Path(__file__).resolve().parents[1] / "scripts/altium"
FILES = ("Library.pas", "PCBGeneric.pas", "PCB.pas", "Generic.pas", "RowsPadVia.pas")


def source(name):
    return strip_comments((ROOT / name).read_text(encoding="utf-8"))


def check_capabilities(text):
    routines = functions(text)
    assert re.findall(r"(?im)^Function\s+PadCustomShapeSupported\b", text) == [
        "Function PadCustomShapeSupported"]
    assert "Result := AltiumVersionCode(0) >= 2208;" in routines["PadCustomShapeSupported"]
    body = routines["PadAdvancedMaskSupported"]
    assert "Client.GetProductVersion" in body
    assert "Major := 0;" in body
    assert "StrToIntDef(Copy(Ver, 1, Pos('.', Ver) - 1), 0)" in body
    assert "Result := Major >= 25;" in body
    assert "If Ver = '21.4.1.30' Then Result := True;" in body
    assert body.count("Result :=") == 2


def check_resolver(body):
    assert re.search(r"If Not PadCustomShapeSupported\(0\) Then Exit;\s+"
                     r"Result := S = eCustomShape;", body)


def test_independent_capabilities_live_in_early_shared_unit():
    check_capabilities(source("Utils.pas"))
    build = (ROOT / "build.py").read_text(encoding="utf-8")
    for name in FILES:
        assert build.index("'Utils.pas'") < build.index(repr(name))
    assert "LibraryAdvancedPadApiSupported" not in source("Library.pas")


def test_every_shape_resolver_is_guarded():
    utils = source("Utils.pas")
    assert len(re.findall(r"\beCustomShape\b", utils)) == 1
    check_resolver(functions(utils)["ShapeIsCustom"])
    calls = re.compile(r"\bShapeIsCustom\(")
    readers = {p.name for p in ROOT.glob("*.pas") if p.name not in ("Utils.pas", "Altium_MCP.pas")
               and calls.search(source(p.name))}
    assert readers == set(FILES)
    for path in ROOT.glob("*.pas"):
        if path.name not in ("Utils.pas", "Altium_MCP.pas"):
            assert "eCustomShape" not in source(path.name)
    counts = []
    for filename in FILES:
        text = source(filename)
        counts.append(text.count("ShapeIsCustom("))
    assert counts == [5, 1, 2, 1, 2], "update expected coverage when adding a reader"


def test_removing_the_shared_gate_is_detected():
    body = functions(source("Utils.pas"))["ShapeIsCustom"]
    broken = body.replace("If Not PadCustomShapeSupported(0) Then Exit;", "")
    assert broken != body
    with pytest.raises(AssertionError):
        check_resolver(broken)


@pytest.mark.parametrize("floor, changed", [
    ("AltiumVersionCode(0) >= 2208", "AltiumVersionCode(0) >= 2207"),
    ("Major >= 25", "Major >= 24"),
    ("Major >= 25", "Major >= 26"),
])
def test_changing_either_capability_floor_is_detected(floor, changed):
    text = source("Utils.pas")
    broken = text.replace(floor, changed)
    assert broken != text
    with pytest.raises(AssertionError):
        check_capabilities(broken)


def test_unknown_shape_is_not_reported_as_round():
    for filename in FILES:
        text = source(filename)
        uses = list(re.finditer(r"\bShapeIsCustom\(", text))
        assert uses
        for use in uses:
            # Restrict this check to the shape branch. The enclosing generic
            # getter also has legitimate round defaults for drill geometry.
            before = text[max(0, use.start() - 1200):use.start()]
            assert re.search(r"If (?:Pad\.TopShape|S|Sh|Shape) = eRounded Then", before)
            assert re.search(r"""(?:ShapeStr|Str|Result|Name|ShapeJ) := '"?(?:unknown|Unknown|Other)"?';""", before)
            after = text[use.end():use.end() + 120]
            assert not re.search(r"""Else (?:ShapeStr|Str|Result|Name|ShapeJ) := '"?[Rr]ound"?';""", after)


@pytest.mark.parametrize("replacement", ["21.4.1.29", "21.4.1.31", "21.4", "21", ""])
def test_changing_exact_mask_exception_is_detected(replacement):
    text = source("Utils.pas")
    broken = text.replace("Ver = '21.4.1.30'", "Ver = '" + replacement + "'")
    assert broken != text
    with pytest.raises(AssertionError):
        check_capabilities(broken)


def test_removing_exact_mask_exception_is_detected():
    text = source("Utils.pas")
    broken = text.replace("If Ver = '21.4.1.30' Then Result := True;", "")
    with pytest.raises(AssertionError):
        check_capabilities(broken)


@pytest.mark.parametrize("unit, routine, first_access", [
    ("PCB.pas", "PCB_PlaceCustomPads", "StackBoard("),
    ("Library.pas", "Lib_AddFootprintCustomPads", "UnitsProblem("),
])
def test_custom_pad_creation_checks_support_before_access(unit, routine, first_access):
    body = functions(source(unit))[routine]
    guard = re.search(r"If Not PadCustomShapeSupported\(0\) Then\s+Begin\s+"
                      r"Result := BuildErrorResponse\(RequestId, 'UNSUPPORTED_VERSION',"
                      r"[^;]+;\s+Exit;\s+End;", body)
    assert guard and guard.end() < body.index(first_access)
    assert body.index(first_access) < body.index("AddPCBObject(Pad)") < body.index("LinkCustomShape")


def test_electrode_checks_both_capabilities_before_creating_a_footprint():
    body = functions(source("Library.pas"))["Lib_CreateFootprint"]
    before = body[:body.index("Name := ExtractJsonValue")]
    assert "ExtractJsonValue(Params, 'electrode')" in before
    assert "(Not PadCustomShapeSupported(0)) Or (Not PadPasteFlagSupported(0))" in before
    assert re.search(r"BuildErrorResponse\(RequestId, 'UNSUPPORTED_VERSION',[^;]+;\s+Exit;", before)
