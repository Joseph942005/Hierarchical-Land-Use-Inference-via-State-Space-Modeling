"""
scripts/validate_coastal_retreat.py
==================================
Runs Coastal Retreat & Shoreline Change Analysis across all 9 coastal districts of Kerala.
Uses real Sentinel-2 L2A optical bands (January 2026 vs January 2025).
Zero mock data: verifies every district and compiles real data validation metrics.
"""
import sys
import os
import time

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "backend"))

from services.coastal_retreat import get_kerala_coastal_retreat_summary
from rules.coastal_districts import ORDERED_DISTRICT_NAMES

print("=" * 80)
print("HELIOS ARMOR — COASTAL RETREAT REAL DATA VALIDATION (9 DISTRICTS)")
print("=" * 80)
print(f"Comparing January 2026 vs January 2025 across all {len(ORDERED_DISTRICT_NAMES)} coastal districts...")
start_time = time.time()

summary = get_kerala_coastal_retreat_summary(newer_year=2026, older_year=2025, force_refresh=True)

elapsed = time.time() - start_time
print(f"\nProcessing finished in {elapsed:.1f} seconds.\n")

print("-" * 120)
print(f"{'District':<20} | {'Years':<12} | {'Older Scene ID':<30} | {'Newer Scene ID':<30} | {'Retreat (m)':<12} | {'Area (km2)':<10} | {'Tide':<10} | {'Status'}")
print("-" * 120)

for d in summary.ranked_districts:
    older_sc = d.older_scene_id[:28] + ".." if d.older_scene_id and len(d.older_scene_id) > 28 else (d.older_scene_id or "--")
    newer_sc = d.newer_scene_id[:28] + ".." if d.newer_scene_id and len(d.newer_scene_id) > 28 else (d.newer_scene_id or "--")
    ret_str = f"{d.retreat_m:.2f} m" if d.retreat_m is not None else "--"
    area_str = f"{d.area_lost_km2:.4f}" if d.area_lost_km2 is not None else "--"
    tide_str = "WARN:Tide" if d.tide_flag else ("OK:" + (d.newer_tide_state or "ok"))
    print(f"{d.district_name:<20} | {d.newer_year}-{d.older_year:<7} | {older_sc:<30} | {newer_sc:<30} | {ret_str:<12} | {area_str:<10} | {tide_str:<10} | {d.status}")

for d in summary.unranked_districts:
    older_sc = d.older_scene_id[:28] + ".." if d.older_scene_id and len(d.older_scene_id) > 28 else (d.older_scene_id or "--")
    newer_sc = d.newer_scene_id[:28] + ".." if d.newer_scene_id and len(d.newer_scene_id) > 28 else (d.newer_scene_id or "--")
    ret_str = f"{d.retreat_m:.2f} m" if d.retreat_m is not None else "--"
    area_str = f"{d.area_lost_km2:.4f}" if d.area_lost_km2 is not None else "--"
    tide_str = "WARN:Tide" if d.tide_flag else ("OK:" + (d.newer_tide_state or "--"))
    print(f"{d.district_name:<20} | {d.newer_year or '--'}-{d.older_year or '--':<7} | {older_sc:<30} | {newer_sc:<30} | {ret_str:<12} | {area_str:<10} | {tide_str:<10} | {d.status}")

print("-" * 120)
print("\nSTATEWIDE AGGREGATION RESULTS:")
print(f"STATEWIDE TOTAL LAND -> SEA: {summary.statewide_total_area_lost_km2:.4f} km2")
print(f"STATEWIDE RETREAT RATE:     {summary.average_retreat_rate_m_per_km:.2f} m/km (length-weighted)")
print(f"VALID DISTRICTS:            {summary.coverage_ratio}")
print(f"EXCLUSION STATEMENT:        {summary.exclusion_statement}")
print(f"TIDE WARNINGS:              {summary.districts_with_tide_warnings}")
print("=" * 80)

