# Create a 3D plot of fares, trip miles and dropoff area based on “Trips from area 8.json"

import json
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

with open('Trips from area 8.json') as f:
    data = json.load(f)

fares = []
trip_miles = []
dropoff_areas = []

for entry in data:
    fare = entry.get('fare')
    miles = entry.get('trip_miles')
    area = entry.get('dropoff_community_area')
    if any(value in (None, '', 'NA') for value in (fare, miles, area)):
        continue
    fares.append(float(fare))
    trip_miles.append(float(miles))
    dropoff_areas.append(float(area))

fig = plt.figure()
ax = fig.add_subplot(111, projection='3d')
ax.scatter(fares, trip_miles, dropoff_areas, alpha=0.5)
ax.set_xlabel('Fare ($)')
ax.set_ylabel('Trip Miles')
ax.set_zlabel('Dropoff Community Area')
ax.set_title('Fares, Trip Miles, and Dropoff Area')
fig.tight_layout()
plt.savefig('3d_fares_miles_dropoff_area.png', dpi=150)
plt.show()