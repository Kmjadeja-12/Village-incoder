# Kheti Seva Village Geocoder

A production-ready Python project that reads village records directly from a Supabase database, geocodes each village using the full administrative hierarchy, and updates the database with latitude, longitude, and PostGIS geography points.

## Features
- **Administrative Hierarchy Search**: Geocodes using `<Village>, <Taluka>, <District>, Gujarat, India`.
- **PostGIS Integration**: Updates `latitude`, `longitude`, and automatically calculates the `location` GEOGRAPHY point using a Postgres Trigger.
- **Resilient**: Batch processing, auto-resume on interruption, and HTTP retries using `tenacity`.
- **Modular**: The geocoding provider can be swapped easily by implementing the `Geocoder` interface.
- **Reporting**: Logs failed queries to `failed_villages.csv` and displays a live `tqdm` progress bar with ETA.

## Setup Instructions

1. **Install Dependencies**
   Requires Python 3.12+.
   ```bash
   pip install -r requirements.txt
   ```

2. **Environment Variables**
   Copy `.env.example` to `.env` and fill in your credentials.
   ```bash
   cp .env.example .env
   ```
   *Note: `DATABASE_URL` is required for the script to automatically set up the schema and triggers.*

3. **Database Schema**
   When you run the script, it will use the `DATABASE_URL` to automatically run `setup.sql`, which:
   - Adds `latitude`, `longitude`, and `location` columns.
   - Creates a database trigger to automatically update the `location` PostGIS column whenever coordinates are set.
   - Creates a view `vw_villages_to_geocode` that joins your `villages`, `subdistricts`, and `districts` tables.
   
   *If you prefer not to use `DATABASE_URL`, you can manually execute `setup.sql` in your Supabase SQL Editor.*

## Running the Script

Start the geocoding process:
```bash
python main.py
```

If the script is interrupted, you can safely run it again. It only queries villages where `latitude IS NULL`, so it will resume exactly where it left off.
