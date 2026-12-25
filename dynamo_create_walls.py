# Dynamo > Python Script node (CPython3) - Revit 2027
# Inputs (connect nodes to IN ports, in this order):
#  IN[0] walls CSV path        e.g. C:\Temp\Ground_walls.csv
#  IN[1] columns CSV path      e.g. C:\Temp\Ground_columns.csv   (or "" to skip columns)
#  IN[2] level name            e.g. "Level 1"        (must exist in the project)
#  IN[3] structural wall type  e.g. "Generic - 200mm"
#  IN[4] partition wall type   e.g. "Generic - 100mm"
#  IN[5] wall height in mm     e.g. 3500
#  IN[6] column type           e.g. "Concrete-Rectangular-Column : 600 x 600mm"  (or "" to skip)
#  IN[7] offset X in mm        0 at first - see note below
#  IN[8] offset Y in mm        0 at first
# NOTE: try ONE small test first. If the walls land away from the linked CAD, put the
# difference in IN[7]/IN[8] (mm) and Undo (Ctrl+Z) in Revit before re-running.
import clr, csv
clr.AddReference('RevitAPI')
clr.AddReference('RevitServices')
from Autodesk.Revit.DB import (FilteredElementCollector, Level, WallType, Wall, Line, XYZ,
                               FamilySymbol)
from Autodesk.Revit.DB.Structure import StructuralType
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager

doc = DocumentManager.Instance.CurrentDBDocument
walls_csv, cols_csv, level_name, t_struct, t_part, height_mm, col_type, dx, dy = IN[:9]
MM = 1.0 / 304.8

level = next((l for l in FilteredElementCollector(doc).OfClass(Level) if l.Name == level_name), None)
if level is None:
    raise Exception("Level not found: " + str(level_name))

def find_wall_type(name):
    t = next((t for t in FilteredElementCollector(doc).OfClass(WallType) if t.Name == name), None)
    if t is None:
        raise Exception("Wall type not found: " + name)
    return t

types = {"structural": find_wall_type(t_struct), "partition": find_wall_type(t_part)}
z = level.Elevation
log = {"walls": 0, "columns": 0, "errors": []}

TransactionManager.Instance.EnsureInTransaction(doc)
with open(walls_csv, newline="") as f:
    for r in csv.DictReader(f):
        try:
            p1 = XYZ(float(r["x1_mm"]) * MM + dx * MM, float(r["y1_mm"]) * MM + dy * MM, z)
            p2 = XYZ(float(r["x2_mm"]) * MM + dx * MM, float(r["y2_mm"]) * MM + dy * MM, z)
            Wall.Create(doc, Line.CreateBound(p1, p2), types[r["kind"]].Id, level.Id,
                        height_mm * MM, 0.0, False, r["kind"] == "structural")
            log["walls"] += 1
        except Exception as ex:
            log["errors"].append(str(ex)[:80])

if cols_csv and col_type:
    sym = next((s for s in FilteredElementCollector(doc).OfClass(FamilySymbol)
                if s.FamilyName + " : " + s.Name == col_type), None)
    if sym is None:
        log["errors"].append("Column type not found: " + col_type)
    else:
        if not sym.IsActive:
            sym.Activate()
        with open(cols_csv, newline="") as f:
            for r in csv.DictReader(f):
                try:
                    p = XYZ(float(r["cx_mm"]) * MM + dx * MM, float(r["cy_mm"]) * MM + dy * MM, z)
                    doc.Create.NewFamilyInstance(p, sym, level, StructuralType.Column)
                    log["columns"] += 1
                except Exception as ex:
                    log["errors"].append(str(ex)[:80])
TransactionManager.Instance.TransactionTaskDone()

OUT = "walls: {} | columns: {} | errors: {}".format(log["walls"], log["columns"], len(log["errors"])), log["errors"][:10]
