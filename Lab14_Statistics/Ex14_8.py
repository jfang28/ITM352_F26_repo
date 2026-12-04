# Create a heatmap from pickup_community_area and dropoff_community_area based on “taxi trips Fri 7_7_2017.csv”

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


data_path = Path(__file__).with_name("taxi trips Fri 7_7_2017.csv")
data = pd.read_csv(
    data_path,
    usecols=["pickup_community_area", "dropoff_community_area"],
)

areas = data.apply(pd.to_numeric, errors="coerce").dropna()
valid_areas = areas.ge(1).all(axis=1) & areas.le(77).all(axis=1)
areas = areas.loc[valid_areas].astype(int)
if areas.empty:
    raise ValueError("The CSV contains no trips with valid pickup and dropoff areas.")

community_areas = range(1, 78)
trip_counts = pd.crosstab(
    areas["pickup_community_area"],
    areas["dropoff_community_area"],
).reindex(index=community_areas, columns=community_areas, fill_value=0)

fig, ax = plt.subplots(figsize=(16, 15))
sns.heatmap(
    trip_counts,
    cmap="YlOrRd",
    square=True,
    cbar_kws={"label": "Number of trips"},
    ax=ax,
)
ax.set_xlabel("Dropoff Community Area")
ax.set_ylabel("Pickup Community Area")
ax.set_title("Taxi Trips by Pickup and Dropoff Community Area (July 7, 2017)")
fig.tight_layout()
fig.savefig(Path(__file__).with_name("taxi_trips_community_area_heatmap.png"), dpi=150)
plt.show()
