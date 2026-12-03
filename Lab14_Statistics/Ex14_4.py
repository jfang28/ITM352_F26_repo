# Create a scatter plot of fare and tips.


import json
import matplotlib.pyplot as plt

with open('Trips_Fri07072017T4 trip_miles gt1.json') as f:
    data = json.load(f)

fares = []
tips = []

for entry in data:
    fare = entry.get('fare')
    tip = entry.get('tips')
    if fare in (None, '', 'NA') or tip in (None, '', 'NA'):
        continue
    fares.append(float(fare))
    tips.append(float(tip))

plt.scatter(fares, tips, alpha=0.5)
plt.xlabel('Fare ($)')
plt.ylabel('Tips ($)')
plt.title('Taxi Fares vs. Tips')
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig('fare_vs_tips_scatter.png', dpi=150)
plt.show()