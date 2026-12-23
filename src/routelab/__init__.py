"""Route Lab builds paired, repeatable grid replanning benchmarks."""
from ._dstar import DStarLitePlanner, DStarTrip, dstar_planner
from ._dstar_fast import FastDStarTrip
from ._mpaa import MPAATrip
from .bench import POLICIES, Alert, Plan, Result, alerts, benchmark, limited, repair, solve, write_csv
from .layouts import (
    LAYOUT_KINDS,
    Scenario,
    corridors_grid,
    load_movingai,
    load_movingai_scen,
    make_grid,
    parse_movingai,
    rooms_grid,
    warehouse_grid,
)
from .maps import Grid
from .motion import (
    CLUSTER_SHAPES,
    search_general,
    GeneralDStarTrip,
    GeneralTrip,
    GeneralTripStep,
    dijkstra_distance,
    general_cap0p,
    general_paired_trip,
    route_cost,
)
from .selector import (
    DEFAULT_SELECTOR,
    AutoPlannerSelector,
    GridFeatures,
    extract_grid_features,
    recommend_planner,
)
from .stats import PairedStats, paired_comparison, wilcoxon_signed_rank
from .trips import Trip, TripStep, paired_trip

__version__ = "0.5.0"
__all__ = [
    "CLUSTER_SHAPES",
    "DEFAULT_SELECTOR",
    "LAYOUT_KINDS",
    "MPAATrip",
    "POLICIES",
    "Alert",
    "AutoPlannerSelector",
    "DStarLitePlanner",
    "DStarTrip",
    "FastDStarTrip",
    "GeneralDStarTrip",
    "GeneralTrip",
    "GeneralTripStep",
    "Grid",
    "GridFeatures",
    "PairedStats",
    "Plan",
    "Result",
    "Scenario",
    "Trip",
    "TripStep",
    "alerts",
    "benchmark",
    "corridors_grid",
    "dijkstra_distance",
    "dstar_planner",
    "extract_grid_features",
    "general_cap0p",
    "general_paired_trip",
    "limited",
    "load_movingai",
    "load_movingai_scen",
    "make_grid",
    "paired_comparison",
    "paired_trip",
    "parse_movingai",
    "recommend_planner",
    "repair",
    "rooms_grid",
    "route_cost",
    "search_general",
    "solve",
    "warehouse_grid",
    "wilcoxon_signed_rank",
    "write_csv",
]
