# app.py — Turismo por Departamento (Streamlit) con paletas de color
import os, unicodedata
import pandas as pd
import geopandas as gpd
import streamlit as st
import plotly.express as px
from streamlit_folium import st_folium
import folium

st.set_page_config(page_title="Turismo por Departamento", layout="wide")

# ------------------ utilidades ------------------
def norm_txt(s):
    if pd.isna(s): return s
    s = str(s).strip().upper()
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    return " ".join(s.split())

EQUIV = {
    # Bogotá (todas las variantes -> estándar con coma)
    "BOGOTA D C": "BOGOTA, D.C.",
    "BOGOTA DC": "BOGOTA, D.C.",
    "BOGOTA D.C.": "BOGOTA, D.C.",
    "SANTAFE DE BOGOTA": "BOGOTA, D.C.",
    "BOGOTA": "BOGOTA, D.C.",
    # San Andrés
    "SAN ANDRES Y PROVIDENCIA": "SAN ANDRES, PROVIDENCIA Y SANTA CATALINA",
    "ARCHIPIELAGO DE SAN ANDRES PROVIDENCIA Y SANTA CATALINA": "SAN ANDRES, PROVIDENCIA Y SANTA CATALINA",
    # Tildes que suelen variar en shapes
    "CORDOBA": "CORDOBA",
    "NARINO": "NARINO",
    "GUAINIA": "GUAINIA",
    "VAUPES": "VAUPES",
}
def apply_equiv(s):
    s0 = norm_txt(s)
    return EQUIV.get(s0, s0)

# ------------------ carga de datos ------------------
def load_turismo():
    path = "data/turismo_nacional.csv"
    if not os.path.exists(path):
        st.error("No encuentro data/turismo_nacional.csv")
        st.stop()
    df = pd.read_csv(path, encoding="utf-8")

    # Esperadas: ID, Departamento, Latitud, Longitud, Destino, Visitantes, Temporada
    cols = {c.lower(): c for c in df.columns}
    if "departamento" not in cols or "visitantes" not in cols:
        st.error("El CSV debe tener columnas 'Departamento' y 'Visitantes'.")
        st.stop()

    df = df.rename(columns={cols["departamento"]: "Departamento", cols["visitantes"]: "Valor"})
    if "destino" in cols:   df = df.rename(columns={cols["destino"]: "Destino"})
    if "temporada" in cols: df = df.rename(columns={cols["temporada"]: "Temporada"})

    df["DEPTO_NORM"] = df["Departamento"].map(norm_txt).map(apply_equiv)
    df["Valor"] = pd.to_numeric(df["Valor"], errors="coerce").fillna(0)
    return df

def load_geo():
    path = "data/deptos_simplificado.geojson"
    if not os.path.exists(path):
        st.error("No encuentro data/deptos_simplificado.geojson. Genera ese archivo primero.")
        st.stop()
    gdf = gpd.read_file(path)
    cand_nom = [c for c in gdf.columns if "nom" in c.lower() or "depto" in c.lower() or "nombre" in c.lower()]
    nom_col = cand_nom[0] if cand_nom else gdf.columns[0]
    gdf = gdf.rename(columns={nom_col: "DPTO_NOMBRE"})
    gdf["DEPTO_NORM"] = gdf["DPTO_NOMBRE"].map(norm_txt).map(apply_equiv)
    return gdf

# ------------------ app ------------------
st.sidebar.title("Turismo Colombia")
page = st.sidebar.radio("Navegación", ["Contexto", "Análisis", "Geo"])

df  = load_turismo()
gdf = load_geo()

# ---- Filtros globales ----
destinos   = sorted(df["Destino"].dropna().unique().tolist()) if "Destino" in df.columns else []
temporadas = sorted(df["Temporada"].dropna().unique().tolist()) if "Temporada" in df.columns else []
with st.sidebar:
    sel_dest = st.multiselect("Destino", destinos, default=destinos if destinos else [])
    sel_temp = st.multiselect("Temporada", temporadas, default=temporadas if temporadas else [])

def apply_filters(dfin):
    dff = dfin.copy()
    if "Destino" in dff.columns and sel_dest:
        dff = dff[dff["Destino"].isin(sel_dest)]
    if "Temporada" in dff.columns and sel_temp:
        dff = dff[dff["Temporada"].isin(sel_temp)]
    return dff
df_f = apply_filters(df)

# ---- Apariencia (colores) ----
paletas_plotly = {
    "Set2": px.colors.qualitative.Set2,
    "Pastel": px.colors.qualitative.Pastel,
    "Bold": px.colors.qualitative.Bold,
    "Dark24": px.colors.qualitative.Dark24,
    "Vivid": px.colors.qualitative.Vivid,
}
escala_mapa = ["YlOrRd", "OrRd", "YlGnBu", "BuPu", "PuBuGn", "Greens", "Blues", "Purples"]

with st.sidebar:
    paleta_sel = st.selectbox("Paleta (gráficos)", list(paletas_plotly.keys()), index=0)
    mapa_sel   = st.selectbox("Escala del mapa", escala_mapa, index=0)

palette = paletas_plotly[paleta_sel]

# ------------------ páginas ------------------
if page == "Contexto":
    st.header("Contexto del dataset")
    st.markdown("""
Dataset: **turismo_nacional.csv**  
Columnas clave: `Departamento`, `Visitantes` (→ `Valor`), `Destino`, `Temporada`, `Latitud`, `Longitud`.  
**Merge por NOMBRE** de departamento (sin códigos DANE).
""")

    st.subheader("Vista previa (primeras 50 filas)")
    st.dataframe(df_f.head(50), use_container_width=True)

    c_deptos = df_f["DEPTO_NORM"].nunique()
    total    = int(df_f["Valor"].sum())
    colA, colB, colC = st.columns(3)
    with colA: st.metric("Departamentos (con filtro)", c_deptos)
    with colB: st.metric("Total visitantes", f"{total:,}".replace(",", "."))
    if "Destino" in df_f.columns and not df_f.empty:
        top_dest = df_f.groupby("Destino")["Valor"].sum().sort_values(ascending=False).index[0]
        with colC: st.metric("Destino líder", top_dest)

elif page == "Análisis":
    st.header("Análisis descriptivo")

    # Ranking por dpto
    df_dep = (df_f.groupby("DEPTO_NORM", as_index=False)["Valor"].sum()
              .sort_values("Valor", ascending=False))

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Ranking por Departamento")
        st.dataframe(df_dep.rename(columns={"DEPTO_NORM": "Departamento"}), use_container_width=True)
        st.download_button(
            "Descargar ranking por dpto (CSV)",
            data=df_dep.to_csv(index=False).encode("utf-8"),
            file_name="ranking_departamento.csv",
            mime="text/csv"
        )
    with col2:
        st.subheader("Top 15 (barras)")
        fig = px.bar(
            df_dep.head(15),
            x="DEPTO_NORM", y="Valor",
            labels={"DEPTO_NORM":"Departamento"},
            color_discrete_sequence=palette
        )
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Distribución por Destino / Temporada")
    col3, col4 = st.columns(2)
    if "Destino" in df_f.columns:
        dist_dest = df_f.groupby("Destino", as_index=False)["Valor"].sum().sort_values("Valor", ascending=False)
        with col3:
            fig2 = px.bar(dist_dest, x="Destino", y="Valor", color_discrete_sequence=palette)
            st.plotly_chart(fig2, use_container_width=True)
            st.download_button("Descargar por Destino (CSV)",
                data=dist_dest.to_csv(index=False).encode("utf-8"),
                file_name="distribucion_destino.csv", mime="text/csv")
    if "Temporada" in df_f.columns:
        dist_temp = df_f.groupby("Temporada", as_index=False)["Valor"].sum().sort_values("Valor", ascending=False)
        with col4:
            fig3 = px.bar(dist_temp, x="Temporada", y="Valor", color_discrete_sequence=palette)
            st.plotly_chart(fig3, use_container_width=True)
            st.download_button("Descargar por Temporada (CSV)",
                data=dist_temp.to_csv(index=False).encode("utf-8"),
                file_name="distribucion_temporada.csv", mime="text/csv")

elif page == "Geo":
    st.header("Mapa coroplético por Departamento")

    # Agregado por dpto con filtros
    df_dep = df_f.groupby("DEPTO_NORM", as_index=False)["Valor"].sum()
    gdf_m  = gdf.merge(df_dep, on="DEPTO_NORM", how="left")
    gdf_m["Valor"] = gdf_m["Valor"].fillna(0)

    # Aviso de faltantes por nombre
    faltantes = sorted(set(df_dep["DEPTO_NORM"]) - set(gdf["DEPTO_NORM"]))
    if faltantes:
        st.warning(f"Revisar equivalencias, estos departamentos no aparecieron en el mapa: {faltantes}")

    # Mapa base
    m = folium.Map(location=[4.6, -74.1], zoom_start=5, tiles="cartodbpositron")

    # Choropleth con escala elegida
    folium.Choropleth(
        geo_data=gdf_m.to_json(),
        data=gdf_m,
        columns=["DEPTO_NORM", "Valor"],
        key_on="feature.properties.DEPTO_NORM",
        fill_color=mapa_sel,       # <--- escala de color seleccionada
        fill_opacity=0.85, line_opacity=0.7,
        legend_name="Visitantes (total)"
    ).add_to(m)

    # Tooltip con nombre + visitantes (según filtros activos)
    gdf_m["Valor_int"] = gdf_m["Valor"].fillna(0).astype(int)
    gdf_m["Valor_fmt"] = gdf_m["Valor_int"].map(lambda x: f"{x:,}".replace(",", "."))

    folium.GeoJson(
        gdf_m[["DPTO_NOMBRE", "DEPTO_NORM", "Valor_int", "Valor_fmt", "geometry"]].to_json(),
        name="departamentos",
        tooltip=folium.GeoJsonTooltip(
            fields=["DPTO_NOMBRE", "Valor_fmt"],
            aliases=["Departamento", "Visitantes"],
            labels=True,
            sticky=False
        )
    ).add_to(m)

    st_data = st_folium(m, width=1100, height=600)

    # Clic -> detalle
    clicked = None
    if st_data and "last_object_clicked" in st_data and st_data["last_object_clicked"]:
        props = st_data["last_object_clicked"].get("properties", {})
        clicked = props.get("DEPTO_NORM") or norm_txt(props.get("DPTO_NOMBRE", ""))

    if clicked:
        st.subheader(f"Detalle: {clicked.title()}")
        det = df_f[df_f["DEPTO_NORM"] == clicked]

        col1, col2 = st.columns(2)
        if "Destino" in det.columns and not det.empty:
            t1 = det.groupby("Destino", as_index=False)["Valor"].sum().sort_values("Valor", ascending=False)
            with col1:
                st.markdown("**Por Destino**")
                st.dataframe(t1, use_container_width=True)
                st.download_button("Descargar (Destino, CSV)",
                                   data=t1.to_csv(index=False).encode("utf-8"),
                                   file_name=f"detalle_{clicked}_destino.csv",
                                   mime="text/csv")
        if "Temporada" in det.columns and not det.empty:
            t2 = det.groupby("Temporada", as_index=False)["Valor"].sum().sort_values("Valor", ascending=False)
            with col2:
                st.markdown("**Por Temporada**")
                st.dataframe(t2, use_container_width=True)
                st.download_button("Descargar (Temporada, CSV)",
                                   data=t2.to_csv(index=False).encode("utf-8"),
                                   file_name=f"detalle_{clicked}_temporada.csv",
                                   mime="text/csv")

        st.markdown(f"**Total departamento:** {int(det['Valor'].sum()):,}".replace(',', '.'))
    else:
        st.caption("Haz clic sobre un departamento para ver su desglose por Destino/Temporada.")

    # --- Verificación de consistencia (auditoría) ---
    with st.expander("Verificación de consistencia (click para abrir)"):
        total_df   = int(df_f["Valor"].sum())
        total_dep  = int(df_dep["Valor"].sum())
        total_mapa = int(gdf_m["Valor"].sum())

        st.write(f"**Total (df_f):** {total_df:,}".replace(",", "."))
        st.write(f"**Total (df_dep agrupado):** {total_dep:,}".replace(",", "."))
        st.write(f"**Total (gdf_m del mapa):** {total_mapa:,}".replace(",", "."))

        if total_df == total_dep == total_mapa:
            st.success("Totales consistentes ✔")
        else:
            st.error("Inconsistencia en totales ❌ — revisa filtros/merge")

        chk = (
            gdf_m[["DEPTO_NORM", "Valor"]]
            .merge(
                df_f.groupby("DEPTO_NORM", as_index=False)["Valor"].sum()
                    .rename(columns={"Valor": "Valor_df"}),
                on="DEPTO_NORM", how="outer"
            )
            .fillna(0)
        )
        chk["diff"] = chk["Valor_df"] - chk["Valor"]
        bad = chk[chk["diff"].abs() > 0.5]
        if bad.empty:
            st.success("Coincidencia por departamento ✔")
        else:
            st.warning("Departamentos con diferencias (df_f vs mapa):")
            st.dataframe(bad.sort_values("diff", key=abs, ascending=False), use_container_width=True)

        dep_sel = st.selectbox("Verificar un departamento", sorted(chk["DEPTO_NORM"].astype(str)))
        v_df = int(chk.loc[chk["DEPTO_NORM"] == dep_sel, "Valor_df"].sum())
        v_map = int(chk.loc[chk["DEPTO_NORM"] == dep_sel, "Valor"].sum())
        if v_df == v_map:
            st.success(f"{dep_sel}: {v_df:,} (df_f) = {v_map:,} (mapa) ✔".replace(",", "."))
        else:
            st.error(f"{dep_sel}: {v_df:,} (df_f) ≠ {v_map:,} (mapa) ❌".replace(",", "."))


