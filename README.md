# VGU World Bank Data Visualization

This project is part of the VGU - Communication and Visualization course. It is an interactive web dashboard that visualizes socioeconomic indicators from the World Bank API for major global economies between 1960 and 2025.

## Features

- **Live Data Fetching**: Pulls the latest indicators directly from the World Bank Open Data API.
- **Interactive Visualizations**: Built with Plotly to feature line charts, bar demographics, pie/donut comparisons, and bubble scatter plots.
- **Custom Theming**: Dark "midnight-blue" gradient aesthetic via Streamlit configuration.
- **Data Export**: Export the live-filtered dashboard dataset as CSV for external analysis.
- **Indicators Covered**: Population (total, gender split, birth/death rates), Economy (GDP, National Income), Employment (Industry vs Agriculture, female share), and Energy Consumption.

## Prerequisites

- [Conda](https://docs.conda.io/en/latest/miniconda.html) installed.
- Python 3.9+

## Setup & Running Locally

1. **Activate the environment**:
   The project uses a conda environment named `turlio`. You should activate it or ensure it has the required dependencies.
   ```bash
   conda activate turlio
   pip install -r requirements.txt
   ```

2. **Run the Dashboard**:
   You can securely launch the dashboard using the provided entrypoint script, which handles port checking and background execution safely:
   ```bash
   chmod +x entrypoint.sh
   ./entrypoint.sh
   ```
   *Alternatively, run it manually:*
   ```bash
   streamlit run app.py
   ```
