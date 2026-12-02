# Write Python code that checks if the SciPy, statsmodels, matplotlib packages are installed


packages = ['scipy', 'statsmodels', 'matplotlib']

for package in packages:
    try:
        __import__(package)
        print(f"{package} is installed.")
    except ImportError:
        print(f"{package} is not installed.")