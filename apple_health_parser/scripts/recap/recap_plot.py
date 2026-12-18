import io

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from apple_health_parser.config.definitions import PlotType


def get_recap_figures(
    flag: str,
    df_merged: pd.DataFrame,
    df_day: pd.DataFrame,
    week_labels: list[str],
    month_annotations: list[dict],
    axis_label: str,
    plot_type: PlotType,
    metric_color: str,
) -> tuple[go.Figure, go.Figure]:
    """
    Build the bar/line chart and box plot figures for the year recap.

    This only builds the Plotly figures themselves (no image rasterization, so no
    `kaleido` dependency) - suitable for callers that render the figures directly
    (e.g. interactively, or via `Figure.to_html()`), as opposed to `get_recap_plots()`
    which rasterizes them to static images for embedding in a PDF.

    Args:
        flag (str): Health data type identifier to determine the appropriate plot settings (e.g. "HKQuantityTypeIdentifierDistanceWalkingRunning")
        df_merged (pd.DataFrame): DataFrame containing the weekly data
        df_day (pd.DataFrame): DataFrame containing the daily data for the box plot
        week_labels (list[str]): List of week labels for the x-axis
        month_annotations (list[dict]): List of annotation dicts for month labels
        axis_label (str): Label for the y-axis (e.g. "Distance (km)")
        plot_type (PlotType): Type of plot to generate (e.g. PlotType.BAR)
        metric_color (str): Hex color code for the metric (e.g. "#fe5841")

    Returns:
        tuple[go.Figure, go.Figure]: Tuple containing the bar/line chart figure and the box plot figure
    """

    fig = go.Figure()

    if plot_type == PlotType.BAR:
        bar_kwargs = dict(
            x=week_labels,
            y=df_merged["value"],
            name=axis_label,
        )

        # Time in daylight gets a special color mapping based on the value
        if flag == "HKQuantityTypeIdentifierTimeInDaylight":
            bar_kwargs["marker"] = dict(
                color=df_merged["value"],
                colorscale=[[0, "#1a237e"], [1, "#ffd700"]],
            )
        else:
            # Other metrics use a single color
            bar_kwargs["marker_color"] = metric_color

        fig.add_trace(go.Bar(**bar_kwargs))

    elif plot_type == PlotType.LINE:
        fig.add_trace(
            go.Scatter(
                x=week_labels,
                y=df_merged["value"],
                mode="lines",
                name=axis_label,
                line_color=f"{metric_color}",
                line_shape="spline",
                marker=dict(size=6),
            )
        )

    fig.update_layout(
        width=900,
        height=450,
        xaxis=dict(
            # Pin the visible range to all weeks, so trailing weeks with no data
            # are never clipped when Plotly auto-ranges (e.g. on resize for PDF export).
            range=[-0.5, len(week_labels) - 0.5],
            tickangle=-90,
            tickvals=week_labels,
            ticktext=week_labels,
            showline=False,
            mirror=False,
        ),
        yaxis=dict(showline=False, mirror=False),
        yaxis_title=axis_label,
        template="simple_white",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        margin=dict(l=0, r=0, t=0, b=60),  # Add bottom margin for annotations
        annotations=month_annotations,
    )

    fig_box = go.Figure()
    fig_box.add_trace(
        go.Box(
            x=df_day,
            marker_color=f"{metric_color}",
            boxpoints="all",
            pointpos=-2,
            notched=True,
            marker=dict(size=3),
        )
    )

    fig_box.update_layout(
        xaxis=dict(title=axis_label, showline=False, mirror=False),
        yaxis=dict(visible=False),
        width=600,
        height=100,
        template="simple_white",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        margin=dict(l=0, r=0, t=0, b=20),
    )

    return fig, fig_box


def get_recap_plots(
    flag: str,
    df_merged: pd.DataFrame,
    df_day: pd.DataFrame,
    week_labels: list[str],
    month_annotations: list[dict],
    axis_label: str,
    plot_type: PlotType,
    metric_color: str,
) -> tuple[io.BytesIO, io.BytesIO, io.BytesIO]:
    """
    Generate the bar chart, box plot and heatmap for the year recap, rasterized to static SVG images.

    Args:
        flag (str): Health data type identifier to determine the appropriate plot settings (e.g. "HKQuantityTypeIdentifierDistanceWalkingRunning")
        df_merged (pd.DataFrame): DataFrame containing the weekly data
        df_day (pd.DataFrame): DataFrame containing the daily data for the box plot
        week_labels (list[str]): List of week labels for the x-axis
        month_annotations (list[dict]): List of annotation dicts for month labels
        axis_label (str): Label for the y-axis (e.g. "Distance (km)")
        plot_type (PlotType): Type of plot to generate (e.g. PlotType.BAR)
        metric_color (str): Hex color code for the metric (e.g. "#fe5841")

    Returns:
        tuple[io.BytesIO, io.BytesIO, io.BytesIO]: Tuple containing the SVG image data
            - Bar chart image data
            - Box plot image data
            - Month/day heatmap image data (PNG, not SVG)
    """
    fig, fig_box = get_recap_figures(
        flag,
        df_merged,
        df_day,
        week_labels,
        month_annotations,
        axis_label,
        plot_type,
        metric_color,
    )

    fig_heatmap = get_recap_heatmap(df_day, axis_label, metric_color)

    image = io.BytesIO(fig.to_image(format="svg"))
    box_image = io.BytesIO(fig_box.to_image(format="svg"))
    # PNG, not SVG: fpdf2's SVG parser rejects the paths kaleido emits for a heatmap,
    # and a dense colour grid gains nothing from staying vector
    heatmap_image = io.BytesIO(fig_heatmap.to_image(format="png", scale=2))

    return image, box_image, heatmap_image


MONTH_LABELS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]


def get_recap_heatmap(
    df_day: pd.Series,
    axis_label: str,
    metric_color: str,
) -> go.Figure:
    """
    Build a month (y) by day-of-month (x) heatmap of the daily values.

    Args:
        df_day (pd.Series): Daily values indexed by day, as returned by `get_recap_stats()`
        axis_label (str): Label for the colorbar (e.g. "Distance (km)")
        metric_color (str): Hex color code for the metric (e.g. "#fe5841")

    Returns:
        go.Figure: Heatmap figure, with every month/day cell present so that any year
            renders on the same 12x31 grid (days a month doesn't have stay blank)
    """
    index = pd.PeriodIndex(df_day.index, freq="D")
    grid = (
        pd.DataFrame(
            {"month": index.month, "day": index.day, "value": df_day.to_numpy()}
        )
        .pivot(index="month", columns="day", values="value")
        .reindex(index=range(1, 13), columns=range(1, 32))
    )

    # Single-hue ramp from the metric's own color, faded to near-transparent at the low
    # end so empty/low cells read as page background on both the light and dark themes
    red, green, blue = (int(metric_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    colorscale = [
        [0.0, f"rgba({red},{green},{blue},0.12)"],
        [1.0, f"rgba({red},{green},{blue},1)"],
    ]

    fig = px.imshow(
        grid,
        x=list(range(1, 32)),
        y=MONTH_LABELS,
        aspect="auto",
        color_continuous_scale=colorscale,
        template="simple_white",
    )

    # Cell values stay off by default; a caller turns them on by copying
    # `meta["texttemplate"]` onto `texttemplate`. The format depends on the metric's
    # magnitude: SI notation keeps step counts inside a cell, but renders a 0.12 kcal
    # value as the badly misleading "120m" (milli).
    vmax = float(df_day.max()) if len(df_day) else 0.0
    if vmax >= 1000:
        texttemplate = "%{z:.2~s}"
    elif vmax >= 10:
        texttemplate = "%{z:.0f}"
    else:
        texttemplate = "%{z:.2f}"

    fig.update_traces(
        zsmooth=False,
        xgap=1,
        ygap=1,
        hoverongaps=False,
        textfont=dict(size=9),
        meta=dict(texttemplate=texttemplate),
    )
    fig.update_layout(
        width=900,
        height=340,
        coloraxis=dict(
            colorbar=dict(
                thickness=8,
                len=0.9,
                outlinewidth=0,
                title=dict(text=axis_label, side="right"),
            )
        ),
        template="simple_white",
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=0, r=0, t=0, b=55),
    )
    fig.update_xaxes(
        title="Day", tickvals=list(range(1, 32)), tickangle=-90, mirror=False
    )
    fig.update_yaxes(title=None, mirror=False)

    return fig
