import time
import sys
import re
from tqdm import tqdm
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import httpx

from config import BATCH_SIZE, GOOGLE_MAPS_API_KEY
from database import get_supabase_client, setup_database
from geocoder import NominatimGeocoder, GoogleMapsGeocoder, PhotonGeocoder
from logger import FailedLogger

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError))
)
def geocode_with_retry(geocoder, query):
    """Executes geocoding with automatic retries on network failures."""
    return geocoder.geocode(query)

def print_progress_status(processed, success, failed, skipped, remaining, is_final=False):
    """Prints the requested progress output format."""
    header = "Final Progress:" if is_final else "--- Progress Update ---"
    tqdm.write(f"\n{header}")
    tqdm.write(f"Processed: {processed}")
    tqdm.write(f"Success: {success}")
    tqdm.write(f"Failed: {failed}")
    tqdm.write(f"Skipped: {skipped}")
    tqdm.write(f"Remaining: {remaining}\n")

def main():
    # 1. Setup Database schema (adds columns, views, and PostGIS triggers)
    setup_database()
    
    # Initialize clients
    supabase = get_supabase_client()
    
    # We use Nominatim by default, and Photon as a free fallback
    primary_geocoder = NominatimGeocoder(user_agent="kheti-seva-geocoder/1.0")
    fallback_geocoder = PhotonGeocoder()
    logger = FailedLogger()
    failed_ids = logger.get_all_failed_ids()
    
    print("Starting geocoding process...")
    if failed_ids:
        print(f"Loaded {len(failed_ids)} previously failed villages to skip.")
    
    # 2. Get the total count of un-geocoded villages from the view
    try:
        count_response = supabase.table('vw_villages_to_geocode') \
            .select('*', count='exact') \
            .is_('latitude', 'null') \
            .limit(1) \
            .execute()
        total_remaining = count_response.count if count_response.count else 0
    except Exception as e:
        print(f"Error querying database view: {e}")
        print("Please ensure you have run setup.sql on your database to create the required view.")
        sys.exit(1)
        
    if total_remaining == 0:
        print("No villages need geocoding. Database is fully updated.")
        return
        
    print(f"Found {total_remaining} villages to geocode.")
    
    start_time = time.time()
    MAX_RUNTIME_SECONDS = 5.5 * 3600 # 5.5 hours. GitHub Actions limit is 6 hours.
    
    processed = 0
    success = 0
    failed = 0
    skipped = 0
    last_processed_id = 0
    
    # 3. Process records in batches using tqdm for a visual progress bar + ETA
    with tqdm(total=total_remaining, desc="Geocoding", dynamic_ncols=True) as pbar:
        while True:
            # Read villages where latitude is null in batches, strictly moving forward by ID
            response = supabase.table('vw_villages_to_geocode') \
                .select('*') \
                .is_('latitude', 'null') \
                .gt('village_id', last_processed_id) \
                .order('village_id') \
                .limit(BATCH_SIZE) \
                .execute()
                
            villages = response.data
            
            if not villages:
                break # All done!
                
            should_stop = False
            for village in villages:
                if time.time() - start_time > MAX_RUNTIME_SECONDS:
                    print("\nApproaching 6-hour execution limit. Stopping cleanly to allow GitHub Actions to commit progress.")
                    should_stop = True
                    break
                    
                v_id = village.get('village_id')
                last_processed_id = v_id  # Track for pagination
                
                # Check if we should skip this village because it already failed previously
                if str(v_id) in failed_ids:
                    skipped += 1
                    processed += 1
                    pbar.update(1)
                    continue
                
                v_name = village.get('village_name', '')
                t_name = village.get('subdistrict_name', '')
                d_name = village.get('district_name', '')
                
                # Clean names (remove census tags like (Ct) or (Og))
                v_name_clean = re.sub(r'\s*\(.*?\)', '', v_name).strip()
                t_name_clean = re.sub(r'\s*\(.*?\)', '', t_name).strip()
                d_name_clean = re.sub(r'\s*\(.*?\)', '', d_name).strip()
                
                # Generate fallback queries that STRICTLY maintain the Taluka and District 
                # to prevent mismatched villages with identical names.
                queries_to_try = [
                    ", ".join([p for p in [v_name_clean, t_name_clean, d_name_clean, "Gujarat", "India"] if p]),
                    # Sometimes map providers expect the explicit word "Taluka"
                    ", ".join([p for p in [v_name_clean, f"{t_name_clean} Taluka", d_name_clean, "Gujarat", "India"] if p])
                ]
                
                # Deduplicate while preserving order
                queries_to_try = list(dict.fromkeys(queries_to_try))
                
                result = None
                
                for query in queries_to_try:
                    try:
                        # 4. Geocode with retries using Nominatim
                        result = geocode_with_retry(primary_geocoder, query)
                        
                        # 4b. Fallback to Photon if not found
                        if not result and fallback_geocoder:
                            result = geocode_with_retry(fallback_geocoder, query)
                        
                        if result:
                            break # Found it! Stop trying broader queries.
                            
                    except Exception as e:
                        logger.log_failure(v_id, query, str(e))
                        
                if result:
                    lat, lon = result
                    
                    # 5. Update the same row in Supabase base table
                    supabase.table('villages').update({
                        'latitude': lat,
                        'longitude': lon
                    }).eq('id', v_id).execute()
                    
                    success += 1
                else:
                    logger.log_failure(v_id, queries_to_try[0], "Not found")
                    failed += 1
                
                processed += 1
                remaining = total_remaining - processed
                
                # Update progress bar
                pbar.update(1)
                
                # 9. Print custom progress format every 10 records
                if processed % 10 == 0:
                    print_progress_status(processed, success, failed, skipped, remaining)
                
                # 5. Wait between requests to respect API limits
                time.sleep(1)
                
            if should_stop:
                break
                
    # Final progress output
    print_progress_status(processed, success, failed, skipped, 0, is_final=True)
    print("Geocoding process completed.")

if __name__ == "__main__":
    main()
