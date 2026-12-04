# Create a scatter plot of fares by trip miles based on “Trips from area 8.json”

import json
import matplotlib.pyplot as plt

with open('Trips from area 8.json') as f:
    data = json.load(f)

trips = []
for entry in data:
    fare = entry.get('fare')
    miles = entry.get('trip_miles')
    if fare in (None, '', 'NA') or miles in (None, '', 'NA'):
        continue
    trips.append((float(fare), float(miles)))

print(f'Trips with valid fare and mileage: {len(trips)}')

trips = [(fare, miles) for fare, miles in trips if miles != 0]
print(f'Trips after removing zero-mile trips: {len(trips)}')

trips = [(fare, miles) for fare, miles in trips if miles >= 2]
print(f'Trips after removing trips under 2 miles: {len(trips)}')

fares = [fare for fare, _ in trips]
trip_miles = [miles for _, miles in trips]

plt.scatter(fares, trip_miles, alpha=0.5)
plt.xlabel('Fare ($)')
plt.ylabel('Trip Miles')
plt.title('Fares vs. Trip Miles (Trips at Least 2 Miles)')
plt.tight_layout()
plt.savefig('FaresXmiles.png', dpi=150)
plt.show()