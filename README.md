# Dokk1 Plans to Data: Reading Flattened CAD Drawings with Python

A study project that turns three floor plans of **Dokk1** (Aarhus, Denmark) into structured data using Python, then analyses the building's walls and columns and prototypes a path back into Revit.

> Educational project. The original architecture is the work of its designers (Schmidt Hammer Lassen Architects). The source DWG files are not included in this repository.

![Wall length per floor](images/wall_length_per_floor.png)

## The problem

The plans I received were "flattened" CAD files: every line sits on **one layer**, inside a single block. In Revit, a linked CAD file can only be filtered by layer, so walls, columns, furniture and site lines cannot be separated.

## The idea

Layer names were useless, but **line weight** was not. The drawer had used different line weights for different building elements, so I filtered by line weight outside Revit:

| Line weight | What it mostly contains |
|---|---|
| 25 (thick) | Columns, cores, structural walls |
| 13 (medium) | Partitions (ground floor); furniture and fixtures (upper floors) |
| 9 and below | Site lines, annotations, details |

## Pipeline

1. **Convert** DWG to DXF (LibreDWG).
2. **Extract** (`extract_walls.py`, using `ezdxf`):
   - Apply the block's insertion point and scale so every floor lands in the same coordinates (the first and second floors were inserted with a scale factor).
   - Small closed squares on the thick line weight become **columns** (centre and size).
   - Walls are drawn as double lines, so the script pairs parallel lines 60 to 600 mm apart and outputs the **centreline and thickness**.
3. **Analyse** (`analysis.ipynb`, using `pandas` and `matplotlib`).
4. **Prototype back to Revit** (`dynamo_create_walls.py`): a Dynamo Python node that reads the CSV and creates walls and columns.

## Results

| Floor | Structural walls (m) | Other lines (m) | Columns |
|---|---|---|---|
| Ground | 378.0 | 848.3 | 119 |
| First | 1003.3 | 345.7 | 48 |
| Second | 298.1 | 676.1 | 45 |

Wall lengths are approximate. See Limitations.

![Wall thickness distribution](images/wall_thickness_distribution.png)
![Column layout per floor](images/column_layout.png)
*Column positions on each floor (metres). The ground floor carries the densest grid.*

### What the data shows

- **The first floor is the most enclosed.** Its structural wall length is roughly 2.7 times the ground floor's, while the ground floor is far more open.
- **A small set of wall thicknesses drives the whole design.** Most segments cluster around 150 to 160 mm, 285 to 300 mm, and a heavier group of roughly 480 mm and above. In a BIM model this means a handful of wall types would cover the building.
- **Column count drops with height** (119, then 48, then 45), which points to a simpler structural layout on the upper floors.

## Limitations (please read)

- Wall lengths come from pairing parallel lines, so a wall can be counted more than once or missed. Treat the numbers as a **comparison between floors**, not as quantity take-off.
- The extractor ignores curved segments (they become straight) and rejects thicknesses above 600 mm, so the heaviest walls are under-represented.
- On the first and second floors the medium line weight is mostly furniture, so the "other lines" column is not a reliable wall measure there.
- The Dynamo prototype was tested on the ground floor. It created the walls, but they needed a manual offset to align with the linked CAD, and I built the final Revit model by hand. The pipeline's value here is the **data extraction and analysis**; automatic model generation is future work.

## Tech stack

Python, ezdxf, NumPy, pandas, Matplotlib, LibreDWG, Revit 2027, Dynamo (Python node).

## How to run

```bash
pip install ezdxf numpy pandas matplotlib
python extract_walls.py Ground_Floor_Plan.dxf out/Ground
```

Then open `analysis.ipynb` in Colab or Jupyter and point it at the generated CSV files.

## Next steps

- Map wall thickness to Revit wall types (150, 300 and 500 mm) so generated models use the right type.
- Read the link's placement transform from the Revit API to remove the manual alignment offset.
- Separate furniture from walls by geometry instead of line weight alone.
- Add door and window detection and room areas.

## Author

[Your name] | [LinkedIn] | [Portfolio]
