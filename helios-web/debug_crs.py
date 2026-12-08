import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))
from services.coastal_retreat import extract_district_observation

obs24 = extract_district_observation("Kasaragod", 2024)
obs25 = extract_district_observation("Kasaragod", 2025)

c24 = obs24.shoreline_geometry['coordinates']
c25 = obs25.shoreline_geometry['coordinates']

print("2024 coords count:", len(c24))
print("2024 first 3:", c24[:3])
print("2024 last 3:", c24[-3:])

print("2025 coords count:", len(c25))
print("2025 first 3:", c25[:3])
print("2025 last 3:", c25[-3:])
