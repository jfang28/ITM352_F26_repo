# Create a histogram from the trip miles data found in the json file https://drive.google.com/file/d/1-kvj2Ore88PGzZ9J7_lPBOvNf5C1ohpQ/view?usp=drive_link. Use trip miles as the X axis and frequency as the Y axis.


from flask import json
import matplotlib.pyplot as plt

with open('trip_miles_data.json') as f:
    data = json.load(f)

trip_miles = [float(entry['trip_miles']) for entry in data]

plt.hist(trip_miles, bins=30, edgecolor='black')
plt.xlabel('Trip Miles')
plt.ylabel('Frequency')
plt.title('Distribution of Trip Miles')
plt.show()
