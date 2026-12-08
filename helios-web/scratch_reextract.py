import sys
import os
import argparse
import logging
import importlib

# Ensure stdout is unbuffered and UTF-8 encoded so terminal/IDE displays progress immediately
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", line_buffering=True)

# Ensure backend directory is in sys.path for standalone execution
_backend_dir = os.path.join(os.path.dirname(__file__), "backend")
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# Load module via importlib to avoid IDE static path warnings when running from workspace root
_cr = importlib.import_module("services.coastal_retreat")
get_district_5year_timeline = _cr.get_district_5year_timeline
compare_district_years = _cr.compare_district_years
extract_district_observation = _cr.extract_district_observation
get_kerala_coastal_retreat_summary = _cr.get_kerala_coastal_retreat_summary


def print_timeline(district_name: str, timeline_data: dict) -> None:
    print(f"\n{'='*60}")
    print(f" DISTRICT: {district_name.upper()} 5-YEAR TIMELINE (2020 - 2026)")
    print(f"{'='*60}")
    print(f"Reference Area       : {timeline_data.get('reference_area', 'N/A')}")
    print(f"Valid Periods Count  : {timeline_data.get('valid_periods_count', 0)} / {timeline_data.get('total_periods_count', 0)}")
    print(f"Cumulative Area Lost : {timeline_data.get('cumulative_area_lost_km2', 0.0):.4f} km²")
    print(f"Cumulative Retreat   : {timeline_data.get('cumulative_retreat_m', 0.0):.2f} m")
    print("-" * 60)
    print(f" {'Period':<12} | {'Retreat (m)':<12} | {'Area Lost (km²)':<15} | {'Status'}")
    print("-" * 60)
    for p in timeline_data.get("pairwise_comparisons", []):
        older = p.get("older_year")
        newer = p.get("newer_year")
        status = p.get("status", "UNKNOWN")
        retreat = f"{p.get('retreat_m'):.2f} m" if p.get("retreat_m") is not None else "N/A"
        area = f"{p.get('area_lost_km2'):.4f} km²" if p.get("area_lost_km2") is not None else "N/A"
        print(f" {f'{older} -> {newer}':<12} | {retreat:<12} | {area:<15} | {status}")
    print("-" * 60)


def print_statewide_summary(summary) -> None:
    print(f"\n{'='*75}")
    print(" KERALA STATEWIDE COASTAL RETREAT SUMMARY (2025 vs 2026)")
    print(f"{'='*75}")
    print(f"Coverage Ratio                : {summary.coverage_ratio}")
    print(f"Average Retreat Rate          : {summary.average_retreat_rate_m_per_km:.2f} m/km")
    print(f"Statewide Total Area Lost     : {summary.statewide_total_area_lost_km2:.4f} km²")
    print(f"Formula                       : {summary.retreat_rate_formula}")
    print("-" * 75)
    print(f" {'Rank':<6} | {'District':<20} | {'Retreat (m)':<12} | {'Area Lost (km²)':<15} | {'Status'}")
    print("-" * 75)
    for d in summary.ranked_districts:
        rank_str = f"#{d.rank}" if d.rank else "-"
        retreat = f"{d.retreat_m:.2f} m" if d.retreat_m is not None else "N/A"
        area = f"{d.area_lost_km2:.4f} km²" if d.area_lost_km2 is not None else "N/A"
        print(f" {rank_str:<6} | {d.district_name:<20} | {retreat:<12} | {area:<15} | {d.status}")
    for d in summary.unranked_districts:
        print(f" {'-':<6} | {d.district_name:<20} | {'N/A':<12} | {'N/A':<15} | {d.status} ({d.status_message})")
    print("-" * 75)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspect or re-extract coastal retreat timelines and statewide summaries.")
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Force live re-extraction of Sentinel-2 satellite imagery from Planetary Computer instead of using cached database."
    )
    parser.add_argument(
        "--district",
        type=str,
        default=None,
        help="Optional single district name to inspect (e.g. Malappuram, Thrissur)."
    )
    args = parser.parse_args()

    mode = "LIVE RE-EXTRACTION (PLANETARY COMPUTER)" if args.refresh else "CACHED DATABASE (FAST)"
    print(f"=== Running Coastal Retreat Analysis [{mode}] ===", flush=True)

    districts_to_show = [args.district] if args.district else ["Malappuram", "Thrissur"]

    for dist in districts_to_show:
        try:
            print(f"\nProcessing timeline for {dist}...", flush=True)
            t_data = get_district_5year_timeline(dist, force_refresh=args.refresh)
            print_timeline(dist, t_data)
        except Exception as e:
            print(f"Error processing {dist}: {e}", file=sys.stderr)

    if not args.district:
        try:
            print("\nGenerating Kerala statewide summary (2025 vs 2026)...", flush=True)
            summary = get_kerala_coastal_retreat_summary(force_refresh=args.refresh)
            print_statewide_summary(summary)
        except Exception as e:
            print(f"Error generating summary: {e}", file=sys.stderr)

    print("\n[Done] Coastal retreat analysis complete.", flush=True)

