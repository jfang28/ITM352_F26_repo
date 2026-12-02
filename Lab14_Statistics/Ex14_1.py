import matplotlib.pyplot as plt

x_values = [1, 2, 3, 4, 5]
y_values = [2, 4, 3, 5, 7]

second_x_values = [1, 2, 3, 4, 5]
second_y_values = [1, 3, 4, 4, 6]

plt.plot(x_values, y_values, label="First data set")
plt.scatter(x_values, y_values, label="First data set points")
plt.plot(second_x_values, second_y_values, label="Second data set")

plt.title("Two Data Sets")
plt.xlabel("X values")
plt.ylabel("Y values")
plt.legend()
plt.show()
