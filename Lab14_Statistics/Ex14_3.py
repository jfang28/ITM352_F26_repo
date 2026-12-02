# Show trip distance and total tips by payment method in one figure.


from flask import json
import matplotlib.pyplot as plt

with open('trip_miles_data.json') as f:
    data = json.load(f)

trip_miles = [float(entry['trip_miles']) for entry in data]

tips_by_payment = {}
for entry in data:
    payment_method = entry.get('payment_type')
    tips = entry.get('tips')
    if payment_method in (None, '', 'NA') or tips in (None, '', 'NA'):
        continue
    tips_by_payment[payment_method] = tips_by_payment.get(payment_method, 0) + float(tips)

fig, (trip_ax, tips_ax) = plt.subplots(1, 2, figsize=(12, 5))

trip_ax.hist(trip_miles, bins=30, edgecolor='black')
trip_ax.set_xlabel('Trip Miles')
trip_ax.set_ylabel('Frequency')
trip_ax.set_title('Distribution of Trip Miles')

tips_ax.bar(tips_by_payment.keys(), tips_by_payment.values())
tips_ax.set_xlabel('Payment Method')
tips_ax.set_ylabel('Total Tips ($)')
tips_ax.set_title('Total Tips by Payment Method')

fig.tight_layout()
plt.show()
