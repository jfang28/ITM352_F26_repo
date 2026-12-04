# Create a scatter plot of fares by trip miles based on “Trips from area 8.json” 

import json
import matplotlib.pyplot as plt

with open('Trips from area 8.json') as f:
    data = json.load(f)

fares = []
trip_miles = []

for entry in data:
    fare = entry.get('fare')
    miles = entry.get('trip_miles')
    if fare in (None, '', 'NA') or miles in (None, '', 'NA'):
        continue
    fares.append(float(fare))
    trip_miles.append(float(miles))

plt.figure()
plt.scatter(fares, trip_miles)
plt.xlabel('Fare ($)')
plt.ylabel('Trip Miles')
plt.title('Fare vs. Trip Miles: plt.scatter')
plt.tight_layout()
plt.savefig('fares_by_trip_miles_scatter.png', dpi=150)

plt.figure()
plt.plot(fares, trip_miles, linestyle='none', marker='.')
plt.xlabel('Fare ($)')
plt.ylabel('Trip Miles')
plt.title('Fare vs. Trip Miles: plt.plot')
plt.tight_layout()
plt.savefig('fares_by_trip_miles_plot.png', dpi=150)

plt.figure()
plt.plot(
    fares,
    trip_miles,
    linestyle='none',
    marker='v',
    color='cyan',
    alpha=0.2
)
plt.xlabel('Fare ($)')
plt.ylabel('Trip Miles')
plt.title('Fare vs. Trip Miles')
plt.tight_layout()
plt.savefig('fares_by_trip_miles_styled.png', dpi=150)
plt.show()