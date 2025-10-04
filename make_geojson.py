# make_geojson.py — generar departamentos desde shapefile municipal
import os
import geopandas as gpd

# --- RUTAS: ajusta si tuvieras otra ubicación ---
SHAPE_DIR = r"C:\Users\migue\Downloads\Geodocker\Data\Shapefiles"
SHAPE_PATH = os.path.join(SHAPE_DIR, "MGN_ADM_MPIO_GRAFICO.shp")
OUT_DIR = r"C:\Users\migue\Downloads\turismo_app\data"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_GEOJSON = os.path.join(OUT_DIR, "deptos_simplificado.geojson")

# --- CARGA + CRS ---
gdf_mpio = gpd.read_file(SHAPE_PATH)
if gdf_mpio.crs is None or gdf_mpio.crs.to_epsg() != 4326:
    gdf_mpio = gdf_mpio.to_crs(4326)

# --- DETECTAR COLUMNAS CLAVE ---
cols_upper = {c.upper(): c for c in gdf_mpio.columns}
cod_candidates = [k for k in cols_upper if "DPTO" in k and ("COD" in k or "CCDGO" in k or "CDGO" in k)]
nom_candidates = [k for k in cols_upper if "DPTO" in k and ("NOM" in k or "CNMBR" in k or "NOMBRE" in k)]
if not cod_candidates:
    raise RuntimeError("No encontré columna de código de dpto (ej. DPTO_CCDGO).")
col_cod = cols_upper[cod_candidates[0]]
col_nom = cols_upper[nom_candidates[0]] if nom_candidates else None

gdf_mpio["DPTO_COD"] = gdf_mpio[col_cod].astype(str).str.zfill(2)
if col_nom:
    gdf_mpio["DPTO_NOMBRE"] = gdf_mpio[col_nom].astype(str).str.strip()

# --- DISSOLVE POR DPTO ---
agg = {"DPTO_NOMBRE": "first"} if col_nom else {}
gdf_dep = gdf_mpio.dissolve(by="DPTO_COD", aggfunc=agg).reset_index()
if "DPTO_NOMBRE" not in gdf_dep.columns:
    gdf_dep["DPTO_NOMBRE"] = gdf_dep["DPTO_COD"]

# --- SIMPLIFICAR Y GUARDAR ---
gdf_dep["geometry"] = gdf_dep["geometry"].simplify(0.005, preserve_topology=True)
gdf_dep.to_file(OUT_GEOJSON, driver="GeoJSON")
print("Listo →", OUT_GEOJSON)
