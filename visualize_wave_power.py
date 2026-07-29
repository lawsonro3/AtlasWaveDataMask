"""Visualize wave power data from wave_power.csv on an interactive Leaflet map.

Reads centroid coordinates and average annual wave power, then renders a
Folium (Leaflet.js) map with color-coded circle markers and a legend.
Outputs a self-contained Leaflet page (wave_power_map.html) and a GeoJSON
file (wave_power.geojson) that can be dragged into kepler.gl.
"""

import json
from pathlib import Path

import folium
import pandas as pd
from branca.colormap import LinearColormap

CSV_PATH = Path(__file__).parent / "wave_power.csv"
OUTPUT_PATH = Path(__file__).parent / "wave_power_map.html"
GEOJSON_PATH = Path(__file__).parent / "wave_power.geojson"
VALUE_COLUMN = "Avg - Annual (kW/m)"


def load_data(csv_path: Path) -> pd.DataFrame:
    """Load the CSV and split the 'Centroid' column into lat/lon floats."""
    df = pd.read_csv(csv_path)
    coords = df["Centroid"].str.split(",", expand=True)
    df["lon"] = coords[0].astype(float)
    df["lat"] = coords[1].astype(float)
    return df


def build_map(df: pd.DataFrame) -> folium.Map:
    """Build a Leaflet map with wave-power circle markers and a legend."""
    center = [df["lat"].mean(), df["lon"].mean()]
    fmap = folium.Map(location=center, zoom_start=11, tiles="CartoDB positron",
                      name="Light (CartoDB Positron)")

    # Additional base layers selectable via the layer control.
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

    vmin = float(df[VALUE_COLUMN].min())
    vmax = float(df[VALUE_COLUMN].max())
    colormap = LinearColormap(
        colors=["#2c7bb6", "#abd9e9", "#ffffbf", "#fdae61", "#d7191c"],
        vmin=vmin,
        vmax=vmax,
        caption="Average Annual Wave Power (kW/m)",
    )

    for _, row in df.iterrows():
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
    fmap.fit_bounds([[df["lat"].min(), df["lon"].min()],
                     [df["lat"].max(), df["lon"].max()]])
    return fmap


def write_geojson(df: pd.DataFrame, geojson_path: Path) -> None:
    """Write a GeoJSON FeatureCollection of points for use in kepler.gl."""
    property_columns = [c for c in df.columns if c not in ("lat", "lon")]
    features = []
    for _, row in df.iterrows():
        properties = {}
        for col in property_columns:
            value = row[col]
            # Cast numpy scalars to native Python types for JSON serialization.
            properties[col] = value.item() if hasattr(value, "item") else value
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(row["lon"]), float(row["lat"])],
            },
            "properties": properties,
        })

    collection = {"type": "FeatureCollection", "features": features}
    with geojson_path.open("w", encoding="utf-8") as f:
        json.dump(collection, f)


def main() -> None:
    df = load_data(CSV_PATH)
    fmap = build_map(df)
    fmap.save(str(OUTPUT_PATH))
    print(f"Wrote {len(df)} points to {OUTPUT_PATH}")
    write_geojson(df, GEOJSON_PATH)
    print(f"Wrote {len(df)} features to {GEOJSON_PATH}")


if __name__ == "__main__":
    main()
