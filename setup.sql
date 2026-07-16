-- Enable PostGIS extension required for the GEOGRAPHY type
CREATE EXTENSION IF NOT EXISTS postgis;

-- 1. Add required columns to the villages table
ALTER TABLE public.villages
ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION,
ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION,
ADD COLUMN IF NOT EXISTS location GEOGRAPHY(POINT, 4326);

-- 2. Create a trigger to automatically update the PostGIS 'location' column 
-- whenever latitude and longitude are updated by the Python script.
CREATE OR REPLACE FUNCTION public.update_village_location()
RETURNS TRIGGER AS $$
BEGIN
    IF NEW.latitude IS NOT NULL AND NEW.longitude IS NOT NULL THEN
        NEW.location := ST_SetSRID(ST_MakePoint(NEW.longitude, NEW.latitude), 4326)::geography;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_update_village_location ON public.villages;

CREATE TRIGGER trg_update_village_location
BEFORE INSERT OR UPDATE OF latitude, longitude ON public.villages
FOR EACH ROW
EXECUTE FUNCTION public.update_village_location();

-- 3. Create a view that joins villages, subdistricts, and districts.
-- The Python script uses this view to construct the geocoding search string.
-- Note: Modify the JOIN conditions if your column names differ (e.g. if they are 'id' instead of 'subdistrict_code')
CREATE OR REPLACE VIEW public.vw_villages_to_geocode AS
SELECT 
    v.id AS village_id,
    v.name_en AS village_name,
    s.name_en AS subdistrict_name,
    d.name_en AS district_name,
    v.latitude,
    v.longitude
FROM 
    public.villages v
LEFT JOIN 
    public.subdistricts s ON v.subdistrict_code = s.subdistrict_code
LEFT JOIN 
    public.districts d ON s.district_code = d.district_code;
