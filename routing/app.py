"""
Delivery Route Planner — Streamlit Web App
==========================================
4 tabs:
  1. CSV Upload   — upload file, map columns, build routes
  2. Dashboard    — summary metrics and charts
  3. Route List   — per-route details with expandable stop tables
  4. Map View     — interactive map colored by route
"""

import io

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from routing.router import MIN_STOPS, P1000_CAPACITY, P700_CAPACITY, build_routes

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Delivery Route Planner",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    .metric-card {
        background: #1e1e2e;
        border-radius: 10px;
        padding: 20px;
        text-align: center;
        border: 1px solid #313244;
    }
    .metric-value {
        font-size: 2.2rem;
        font-weight: 700;
        color: #cba6f7;
    }
    .metric-label {
        font-size: 0.85rem;
        color: #a6adc8;
        margin-top: 4px;
    }
    .color-swatch {
        display: inline-block;
        width: 18px;
        height: 18px;
        border-radius: 4px;
        vertical-align: middle;
        margin-right: 6px;
        border: 1px solid rgba(255,255,255,0.2);
    }
    .warning-box {
        background: #45475a;
        border-left: 4px solid #f38ba8;
        padding: 10px 14px;
        border-radius: 6px;
        margin: 8px 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------

def init_state():
    defaults = {
        "raw_df": None,
        "col_map": None,
        "stops_df": None,
        "route_summary": None,
        "failed_zips": [],
        "build_error": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


init_state()

# ---------------------------------------------------------------------------
# Column auto-detection helpers
# ---------------------------------------------------------------------------

FIELD_ALIASES = {
    "stop_id":     ["stop id", "stopid", "stop_id", "id", "stop"],
    "postal_code": ["postal code", "postalcode", "postal_code", "zip", "zipcode", "zip code"],
    "cube":        ["total cube", "totalcube", "total_cube", "cubes", "cube", "volume"],
    "address":     ["address", "addr", "street"],
    "city":        ["city"],
    "state":       ["state", "st"],
    "firm_name":   ["firm name", "firmname", "firm_name", "customer", "name", "company"],
    "stop_type":   ["stop type", "stoptype", "stop_type", "type"],
    "stop_class":  ["stop class", "stopclass", "stop_class", "class"],
    "wa_num":      ["wa #", "wa#", "wa_num", "work area"],
    "sequence":    ["sequence", "seq"],
    "packages":    ["packages", "pkgs", "pkg"],
    "total_weight":["total weight", "totalweight", "weight"],
    "window_open": ["window open", "windowopen", "window_open", "open"],
    "window_close":["window close", "windowclose", "window_close", "close"],
}

REQUIRED_FIELDS = ["stop_id", "postal_code", "cube"]
OPTIONAL_FIELDS = ["address", "city", "state", "firm_name", "stop_type",
                   "stop_class", "wa_num", "sequence", "packages",
                   "total_weight", "window_open", "window_close"]


def auto_detect_columns(df_cols: list[str]) -> dict[str, str | None]:
    """Return best-guess mapping {field: actual_col} for all fields."""
    lower_map = {c.lower().strip(): c for c in df_cols}
    result = {}
    for field, aliases in FIELD_ALIASES.items():
        matched = None
        for alias in aliases:
            if alias in lower_map:
                matched = lower_map[alias]
                break
        result[field] = matched
    return result


# ---------------------------------------------------------------------------
# Metric card helper
# ---------------------------------------------------------------------------

def metric_card(label: str, value: str, col):
    col.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-value">{value}</div>
            <div class="metric-label">{label}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Tab layout
# ---------------------------------------------------------------------------

st.title("🚚 Delivery Route Planner")

tab1, tab2, tab3, tab4 = st.tabs(
    ["📂 CSV Upload", "📊 Dashboard", "📋 Route List", "🗺️ Map View"]
)

# ===========================================================================
# TAB 1 — CSV UPLOAD
# ===========================================================================

with tab1:
    st.subheader("Upload Delivery CSV")

    uploaded = st.file_uploader(
        "Select your delivery CSV file",
        type=["csv"],
        help="CSV should contain stop addresses, postal codes, and cube volumes.",
    )

    if uploaded is not None:
        try:
            raw_df = pd.read_csv(uploaded, dtype=str)
            raw_df.columns = raw_df.columns.str.strip()
            st.session_state["raw_df"] = raw_df
        except Exception as e:
            st.error(f"Could not parse CSV: {e}")
            st.stop()

    if st.session_state["raw_df"] is not None:
        raw_df = st.session_state["raw_df"]
        df_cols = raw_df.columns.tolist()
        detected = auto_detect_columns(df_cols)

        st.markdown("---")
        st.subheader("Column Mapping")
        st.caption(
            "Auto-detected column names are pre-filled. "
            "Adjust if needed before building routes."
        )

        col_left, col_right = st.columns(2)

        def col_selector(field: str, label: str, required: bool, container):
            options = ["— not mapped —"] + df_cols
            default = detected.get(field)
            idx = (df_cols.index(default) + 1) if default in df_cols else 0
            marker = " *" if required else ""
            return container.selectbox(
                f"{label}{marker}",
                options=options,
                index=idx,
                key=f"col_{field}",
            )

        # Required
        sel_stop_id    = col_selector("stop_id",     "Stop ID",     True,  col_left)
        sel_postal     = col_selector("postal_code", "Postal Code", True,  col_right)
        sel_cube       = col_selector("cube",        "Total Cube",  True,  col_left)
        sel_firm       = col_selector("firm_name",   "Firm Name",   False, col_right)
        sel_address    = col_selector("address",     "Address",     False, col_left)
        sel_city       = col_selector("city",        "City",        False, col_right)
        sel_state      = col_selector("state",       "State",       False, col_left)
        sel_stop_type  = col_selector("stop_type",   "Stop Type",   False, col_right)
        sel_stop_class = col_selector("stop_class",  "Stop Class",  False, col_left)
        sel_seq        = col_selector("sequence",    "Sequence",    False, col_right)
        sel_pkg        = col_selector("packages",    "Packages",    False, col_left)
        sel_weight     = col_selector("total_weight","Total Weight",False, col_right)
        sel_win_open   = col_selector("window_open", "Window Open", False, col_left)
        sel_win_close  = col_selector("window_close","Window Close",False, col_right)

        def resolve(sel):
            return sel if sel != "— not mapped —" else None

        col_map = {
            "stop_id":     resolve(sel_stop_id),
            "postal_code": resolve(sel_postal),
            "cube":        resolve(sel_cube),
            "firm_name":   resolve(sel_firm),
            "address":     resolve(sel_address),
            "city":        resolve(sel_city),
            "state":       resolve(sel_state),
            "stop_type":   resolve(sel_stop_type),
            "stop_class":  resolve(sel_stop_class),
            "sequence":    resolve(sel_seq),
            "packages":    resolve(sel_pkg),
            "total_weight":resolve(sel_weight),
            "window_open": resolve(sel_win_open),
            "window_close":resolve(sel_win_close),
        }

        # Preview
        st.markdown("---")
        st.subheader("Data Preview")
        st.dataframe(raw_df.head(50), use_container_width=True, height=250)
        st.caption(f"Total rows: {len(raw_df):,}")

        st.markdown("---")

        # Validate required fields
        missing_required = [
            f for f in REQUIRED_FIELDS if not col_map.get(f)
        ]

        if missing_required:
            st.warning(
                f"Please map the required fields before building routes: "
                f"{', '.join(missing_required)}"
            )
        else:
            if st.button("🔧 Build Routes", type="primary", use_container_width=True):
                with st.spinner("Geocoding stops and optimizing routes…"):
                    try:
                        # Filter to Delivery stops if stop_type is mapped
                        work_df = raw_df.copy()
                        if col_map["stop_type"]:
                            delivery_mask = (
                                work_df[col_map["stop_type"]]
                                .str.strip()
                                .str.lower()
                                .isin(["delivery"])
                            )
                            work_df = work_df[delivery_mask].reset_index(drop=True)

                        if len(work_df) < MIN_STOPS:
                            st.error(
                                f"Only {len(work_df)} delivery stops found. "
                                f"At least {MIN_STOPS} stops are required for one route."
                            )
                        else:
                            stops_df, route_summary, failed_zips = build_routes(
                                work_df, col_map
                            )
                            st.session_state["stops_df"] = stops_df
                            st.session_state["route_summary"] = route_summary
                            st.session_state["failed_zips"] = failed_zips
                            st.session_state["col_map"] = col_map
                            st.session_state["build_error"] = None
                            st.success(
                                f"Routes built successfully! "
                                f"{len(route_summary)} routes across "
                                f"{len(stops_df):,} stops."
                            )
                    except Exception as e:
                        st.session_state["build_error"] = str(e)
                        st.error(f"Route building failed: {e}")

            if st.session_state.get("failed_zips"):
                st.markdown(
                    f'<div class="warning-box">⚠️ Could not geocode '
                    f'{len(st.session_state["failed_zips"])} postal code(s): '
                    f'{", ".join(st.session_state["failed_zips"][:10])}'
                    f'{"…" if len(st.session_state["failed_zips"]) > 10 else ""}'
                    f'. Affected stops were excluded.</div>',
                    unsafe_allow_html=True,
                )
    else:
        st.info("Upload a CSV file above to get started.")

# ===========================================================================
# TAB 2 — DASHBOARD
# ===========================================================================

with tab2:
    route_summary = st.session_state.get("route_summary")
    stops_df = st.session_state.get("stops_df")

    if route_summary is None:
        st.info("Build routes in the **CSV Upload** tab first.")
        st.stop()

    col_map = st.session_state["col_map"]
    cube_col = col_map["cube"]

    st.subheader("Summary")

    total_stops = len(stops_df)
    total_cubes = round(stops_df[cube_col].astype(float).sum(), 2)
    n_routes = len(route_summary)
    p700_count = (route_summary["truck_type"] == "P700").sum()
    p1000_count = (route_summary["truck_type"] == "P1000").sum()

    c1, c2, c3, c4 = st.columns(4)
    metric_card("Total Stops", f"{total_stops:,}", c1)
    metric_card("Total Cubes", f"{total_cubes:,.1f}", c2)
    metric_card("Routes Built", str(n_routes), c3)
    metric_card("Trucks Used", f"{n_routes} / 16", c4)

    st.markdown("---")

    chart_col1, chart_col2 = st.columns(2)

    # Stops per route bar chart
    with chart_col1:
        st.subheader("Stops per Route")
        fig_stops = px.bar(
            route_summary,
            x="route_label",
            y="stop_count",
            color="route_label",
            color_discrete_map=dict(
                zip(route_summary["route_label"], route_summary["color"])
            ),
            labels={"route_label": "Route", "stop_count": "Stops"},
            text="stop_count",
        )
        fig_stops.add_hline(
            y=MIN_STOPS,
            line_dash="dash",
            line_color="#f38ba8",
            annotation_text=f"Min {MIN_STOPS} stops",
            annotation_position="top left",
        )
        fig_stops.update_traces(textposition="outside")
        fig_stops.update_layout(
            showlegend=False,
            xaxis_tickangle=-45,
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#cdd6f4",
            height=380,
        )
        st.plotly_chart(fig_stops, use_container_width=True)

    # Cubes per route bar chart
    with chart_col2:
        st.subheader("Cubes per Route")
        fig_cubes = px.bar(
            route_summary,
            x="route_label",
            y="total_cubes",
            color="route_label",
            color_discrete_map=dict(
                zip(route_summary["route_label"], route_summary["color"])
            ),
            labels={"route_label": "Route", "total_cubes": "Total Cubes"},
            text="total_cubes",
        )
        fig_cubes.add_hline(
            y=P1000_CAPACITY,
            line_dash="dash",
            line_color="#fab387",
            annotation_text="P1000 max (500)",
            annotation_position="top right",
        )
        fig_cubes.add_hline(
            y=P700_CAPACITY,
            line_dash="dot",
            line_color="#89dceb",
            annotation_text="P700 max (350)",
            annotation_position="top left",
        )
        fig_cubes.update_traces(textposition="outside", texttemplate="%{text:.1f}")
        fig_cubes.update_layout(
            showlegend=False,
            xaxis_tickangle=-45,
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#cdd6f4",
            height=380,
        )
        st.plotly_chart(fig_cubes, use_container_width=True)

    chart_col3, chart_col4 = st.columns(2)

    # Truck type pie chart
    with chart_col3:
        st.subheader("Truck Type Breakdown")
        truck_counts = route_summary["truck_type"].value_counts().reset_index()
        truck_counts.columns = ["Truck", "Count"]
        fig_pie = px.pie(
            truck_counts,
            names="Truck",
            values="Count",
            color="Truck",
            color_discrete_map={"P1000": "#cba6f7", "P700": "#89dceb"},
            hole=0.4,
        )
        fig_pie.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#cdd6f4",
            height=320,
        )
        st.plotly_chart(fig_pie, use_container_width=True)

    # Miles per route
    with chart_col4:
        st.subheader("Driving Miles per Route")
        fig_miles = px.bar(
            route_summary,
            x="route_label",
            y="total_miles",
            color="route_label",
            color_discrete_map=dict(
                zip(route_summary["route_label"], route_summary["color"])
            ),
            labels={"route_label": "Route", "total_miles": "Miles"},
            text="total_miles",
        )
        fig_miles.update_traces(textposition="outside", texttemplate="%{text:.1f}")
        fig_miles.update_layout(
            showlegend=False,
            xaxis_tickangle=-45,
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#cdd6f4",
            height=320,
        )
        st.plotly_chart(fig_miles, use_container_width=True)

    # Over-capacity warning
    over = route_summary[route_summary["over_capacity"]]
    if not over.empty:
        st.error(
            f"⚠️ {len(over)} route(s) exceed their truck's capacity: "
            + ", ".join(over["route_label"].tolist())
        )

# ===========================================================================
# TAB 3 — ROUTE LIST
# ===========================================================================

with tab3:
    route_summary = st.session_state.get("route_summary")
    stops_df = st.session_state.get("stops_df")

    if route_summary is None:
        st.info("Build routes in the **CSV Upload** tab first.")
        st.stop()

    col_map = st.session_state["col_map"]

    st.subheader("Route Summary")

    # Render summary table with color swatches
    for _, row in route_summary.iterrows():
        color = row["color"]
        label = row["route_label"]
        truck = row["truck_type"]
        cap = row["truck_capacity"]
        stops = row["stop_count"]
        cubes = row["total_cubes"]
        miles = row["total_miles"]
        over = row["over_capacity"]
        cap_pct = round(cubes / cap * 100, 1)

        capacity_badge = (
            f'<span style="color:#f38ba8;font-weight:700">⚠ {cap_pct}%</span>'
            if over
            else f'<span style="color:#a6e3a1">{cap_pct}%</span>'
        )

        header_html = (
            f'<span class="color-swatch" style="background:{color}"></span>'
            f'<strong>{label}</strong> &nbsp;|&nbsp; '
            f'🚛 {truck} ({cap} cubes) &nbsp;|&nbsp; '
            f'🛑 {stops} stops &nbsp;|&nbsp; '
            f'📦 {cubes:.1f} cubes ({capacity_badge}) &nbsp;|&nbsp; '
            f'📍 {miles:.1f} mi'
        )

        with st.expander(label, expanded=False):
            st.markdown(header_html, unsafe_allow_html=True)
            st.markdown("")

            # Build display columns for this route's stops
            route_stops = stops_df[stops_df["route_label"] == label].copy()

            display_cols = {}
            for field, header in [
                ("stop_id",     "Stop ID"),
                ("sequence",    "Seq"),
                ("firm_name",   "Firm Name"),
                ("address",     "Address"),
                ("city",        "City"),
                ("stop_class",  "Class"),
                ("cube",        "Cubes"),
                ("total_weight","Weight"),
                ("window_open", "Window Open"),
                ("window_close","Window Close"),
            ]:
                actual = col_map.get(field)
                if actual and actual in route_stops.columns:
                    display_cols[actual] = header

            if display_cols:
                disp_df = route_stops[list(display_cols.keys())].rename(
                    columns=display_cols
                ).reset_index(drop=True)
                disp_df.index += 1
                st.dataframe(disp_df, use_container_width=True, height=300)
            else:
                st.dataframe(route_stops.reset_index(drop=True),
                             use_container_width=True, height=300)

    st.markdown("---")

    # Download full route table
    csv_out = stops_df.copy()
    csv_out = csv_out.drop(columns=["lat", "lon"], errors="ignore")
    csv_buffer = io.StringIO()
    csv_out.to_csv(csv_buffer, index=False)
    st.download_button(
        "⬇️ Download Routes CSV",
        csv_buffer.getvalue(),
        file_name="optimized_routes.csv",
        mime="text/csv",
    )

# ===========================================================================
# TAB 4 — MAP VIEW
# ===========================================================================

with tab4:
    route_summary = st.session_state.get("route_summary")
    stops_df = st.session_state.get("stops_df")

    if route_summary is None:
        st.info("Build routes in the **CSV Upload** tab first.")
        st.stop()

    col_map = st.session_state["col_map"]

    st.subheader("Route Map")

    # Sidebar-style filter inside the tab
    all_labels = route_summary["route_label"].tolist()
    with st.expander("🔍 Filter Routes", expanded=False):
        selected_routes = st.multiselect(
            "Show routes:",
            options=all_labels,
            default=all_labels,
            key="map_filter",
        )

    filtered_stops = stops_df[stops_df["route_label"].isin(selected_routes)]

    if filtered_stops.empty:
        st.warning("No stops to display. Select at least one route above.")
        st.stop()

    # Build hover data list (only mapped columns that exist)
    hover_fields = []
    for field, _ in [
        ("stop_id",    "Stop ID"),
        ("firm_name",  "Firm Name"),
        ("address",    "Address"),
        ("city",       "City"),
        ("cube",       "Cubes"),
        ("stop_class", "Class"),
        ("window_close","Close"),
    ]:
        actual = col_map.get(field)
        if actual and actual in filtered_stops.columns:
            hover_fields.append(actual)

    color_map = dict(zip(route_summary["route_label"], route_summary["color"]))

    fig_map = px.scatter_mapbox(
        filtered_stops,
        lat="lat",
        lon="lon",
        color="route_label",
        color_discrete_map=color_map,
        hover_name=col_map.get("firm_name") or "route_label",
        hover_data=hover_fields if hover_fields else None,
        mapbox_style="open-street-map",
        zoom=10,
        height=650,
        labels={"route_label": "Route"},
        size_max=8,
    )
    fig_map.update_traces(marker=dict(size=8, opacity=0.85))
    fig_map.update_layout(
        margin={"r": 0, "t": 0, "l": 0, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            bgcolor="rgba(30,30,46,0.85)",
            bordercolor="#313244",
            borderwidth=1,
            font=dict(color="#cdd6f4"),
        ),
    )
    st.plotly_chart(fig_map, use_container_width=True)

    # Route color legend below map
    st.markdown("**Route Legend**")
    legend_cols = st.columns(min(len(selected_routes), 4))
    for i, label in enumerate(selected_routes):
        color = color_map.get(label, "#888")
        row = route_summary[route_summary["route_label"] == label].iloc[0]
        legend_cols[i % 4].markdown(
            f'<span class="color-swatch" style="background:{color}"></span>'
            f'**{label}** — {row["stop_count"]} stops · {row["truck_type"]}',
            unsafe_allow_html=True,
        )
