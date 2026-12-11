"""Shared chart style (validated categorical palette, recessive axes, thin marks)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
SERVICE_COLOR = {"Physical Loan": SERIES[0], "Digital Download": SERIES[1], "Room Booking": SERIES[2]}
DEPT_ORDER = ["Computer Science", "Engineering", "Business", "Health Sciences", "Education", "Arts & Humanities"]
DEPT_COLOR = dict(zip(DEPT_ORDER, SERIES[:6]))
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
CRITICAL, GOOD = "#dc3c3d", "#0aac23"
BLUE_SEQ = LinearSegmentedColormap.from_list(
    "blue_seq", ["#f4f8fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])


def apply():
    plt.rcParams.update({
        "font.family": "Times New Roman", "font.size": 9.5, "axes.titlesize": 11.5, "axes.titleweight": "bold",
        "axes.titlelocation": "left", "axes.titlecolor": TEXT, "axes.labelcolor": TEXT2,
        "axes.edgecolor": "#bdbdbd", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
        "xtick.color": TEXT2, "ytick.color": TEXT2, "legend.frameon": False, "legend.fontsize": 9,
        "lines.linewidth": 2, "figure.dpi": 150, "savefig.bbox": "tight", "savefig.facecolor": "white",
    })


def thousands(ax, axis="y"):
    from matplotlib.ticker import FuncFormatter
    f = FuncFormatter(lambda v, _: f"{v:,.0f}")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(f)
