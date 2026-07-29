"""Clip wave power points to the SuitableArea_Rincon polygon and visualize.

Reads wave_power.csv, spatially filters points that fall inside the
SuitableArea_Rincon.shp mask, renders a Folium (Leaflet.js) map with the
mask overlaid, and exports a matching GeoJSON for kepler.gl.

Outputs:
    wave_power_suitable_map.html
    wave_power_suitable.geojson
"""

import os
from pathlib import Path

os.environ.setdefault("SHAPE_RESTORE_SHX", "YES")  # rebuild missing .shx index

import folium
import geopandas as gpd
from branca.colormap import LinearColormap

from visualize_wave_power import VALUE_COLUMN, load_data, write_geojson

BASE_DIR = Path(__file__).parent
CSV_PATH = BASE_DIR / "wave_power.csv"
MASK_PATH = BASE_DIR / "SuitableArea_Rincon.shp"
OUTPUT_PATH = BASE_DIR / "wave_power_suitable_map.html"
GEOJSON_PATH = BASE_DIR / "wave_power_suitable.geojson"


def load_mask(mask_path: Path) -> gpd.GeoDataFrame:
    """Load the suitability polygon, defaulting to EPSG:4326 when CRS absent."""
    gdf = gpd.read_file(mask_path)
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
    return gdf


def clip_points(df, mask: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Return only the points that fall within the mask polygon."""
    points = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df["lon"], df["lat"]),
        crs="EPSG:4326",
    )
    mask = mask.to_crs(points.crs)
    return gpd.sjoin(points, mask[["geometry"]], predicate="within", how="inner")


def build_map(gdf: gpd.GeoDataFrame, mask: gpd.GeoDataFrame) -> folium.Map:
    """Build a Leaflet map of the clipped points with the mask overlaid."""
    center = [gdf["lat"].mean(), gdf["lon"].mean()]
    fmap = folium.Map(location=center, zoom_start=13, tiles="CartoDB positron",
                      name="Light (CartoDB Positron)")

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/"
        "World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri &mdash; Source: Esri, i-cubed, USDA, USGS, "
        "AEX, GeoEye, Getmapping, Aerogrid, IGN, IGP, UPR-EGP, and the GIS "
        "User Community",
        name="Satellite (Esri World Imagery)",
    ).add_to(fmap)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/"
        "World_Topo_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ, TomTom, "
        "Intermap, iPC, USGS, FAO, NPS, NRCAN, GeoBase, Kadaster NL, "
        "Ordnance Survey, Esri Japan, METI, Esri China (Hong Kong), and the "
        "GIS User Community",
        name="Topographic (Esri World Topo)",
    ).add_to(fmap)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(fmap)

    # Suitable-area mask outline.
    folium.GeoJson(
        mask.to_json(),
        name="Suitable Area (Rincon)",
        style_function=lambda _: {
            "color": "#000000",
            "weight": 2,
            "fill": False,
        },
    ).add_to(fmap)

    vmin = float(gdf[VALUE_COLUMN].min())
    vmax = float(gdf[VALUE_COLUMN].max())
    colormap = LinearColormap(
        colors=["#2c7bb6", "#abd9e9", "#ffffbf", "#fdae61", "#d7191c"],
        vmin=vmin,
        vmax=vmax,
        caption="Average Annual Wave Power (kW/m) - Suitable Area",
    )

    for _, row in gdf.iterrows():
        value = row[VALUE_COLUMN]
        popup_html = (
            f"<b>Region:</b> {row['Region (name)']}<br>"
            f"<b>Lat, Lon:</b> {row['lat']:.5f}, {row['lon']:.5f}<br>"
            f"<b>Annual:</b> {value:.3f} kW/m"
        )
        folium.CircleMarker(
            location=[row["lat"], row["lon"]],
            radius=5,
            color=None,
            fill=True,
            fill_color=colormap(value),
            fill_opacity=0.85,
            popup=folium.Popup(popup_html, max_width=250),
            tooltip=f"{value:.3f} kW/m",
        ).add_to(fmap)

    colormap.add_to(fmap)
    folium.LayerControl(collapsed=False).add_to(fmap)
    fmap.fit_bounds([[gdf["lat"].min(), gdf["lon"].min()],
                     [gdf["lat"].max(), gdf["lon"].max()]])
    return fmap


def main() -> None:
    df = load_data(CSV_PATH)
    mask = load_mask(MASK_PATH)
    clipped = clip_points(df, mask)
    print(f"Clipped {len(clipped)} of {len(df)} points inside the mask")

    fmap = build_map(clipped, mask)
    fmap.save(str(OUTPUT_PATH))
    print(f"Wrote map to {OUTPUT_PATH}")

    export_df = clipped.drop(columns=["geometry", "index_right"], errors="ignore")
    write_geojson(export_df, GEOJSON_PATH)
    print(f"Wrote {len(export_df)} features to {GEOJSON_PATH}")


if __name__ == "__main__":
    main()
