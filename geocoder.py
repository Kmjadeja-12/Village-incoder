from abc import ABC, abstractmethod
import httpx

class Geocoder(ABC):
    """
    Abstract interface for a Geocoding service. 
    This allows easy swapping of providers (e.g. OpenStreetMap, Google Maps, Mapbox).
    """
    @abstractmethod
    def geocode(self, query: str) -> tuple[float, float] | None:
        """Takes a query string and returns a tuple of (latitude, longitude) or None."""
        pass


class NominatimGeocoder(Geocoder):
    """
    OpenStreetMap Nominatim geocoder implementation.
    Note: Nominatim requires a user_agent and limits requests to 1 per second.
    """
    def __init__(self, user_agent: str):
        self.user_agent = user_agent
        self.base_url = "https://nominatim.openstreetmap.org/search"
        
    def geocode(self, query: str) -> tuple[float, float] | None:
        headers = {"User-Agent": self.user_agent}
        params = {
            "q": query,
            "format": "json",
            "limit": 1
        }
        
        # We don't catch exceptions here so that the @retry decorator in main.py 
        # can properly handle failures and retry.
        response = httpx.get(self.base_url, params=params, headers=headers, timeout=10.0)
        response.raise_for_status()
        
        data = response.json()
        if data and len(data) > 0:
            return float(data[0]["lat"]), float(data[0]["lon"])
            
        return None

class GoogleMapsGeocoder(Geocoder):
    """
    Google Maps Geocoding API implementation.
    """
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://maps.googleapis.com/maps/api/geocode/json"
        
    def geocode(self, query: str) -> tuple[float, float] | None:
        if not self.api_key:
            return None
            
        params = {
            "address": query,
            "key": self.api_key
        }
        
        response = httpx.get(self.base_url, params=params, timeout=10.0)
        response.raise_for_status()
        
        data = response.json()
        status = data.get("status")
        
        if status == "OK" and len(data.get("results", [])) > 0:
            location = data["results"][0]["geometry"]["location"]
            return float(location["lat"]), float(location["lng"])
        elif status == "ZERO_RESULTS":
            return None
        else:
            raise Exception(f"Google API Error: {status} - {data.get('error_message', 'No message')}")

class PhotonGeocoder(Geocoder):
    """
    Photon geocoder (by Komoot). Free, no API key required.
    Based on OpenStreetMap data but uses ElasticSearch for highly forgiving fuzzy matching.
    """
    def __init__(self):
        self.base_url = "https://photon.komoot.io/api/"
        
    def geocode(self, query: str) -> tuple[float, float] | None:
        params = {
            "q": query,
            "limit": 1
        }
        
        response = httpx.get(self.base_url, params=params, timeout=10.0)
        response.raise_for_status()
        
        data = response.json()
        features = data.get("features", [])
        if features and len(features) > 0:
            coords = features[0]["geometry"]["coordinates"]
            # GeoJSON returns [longitude, latitude]
            return float(coords[1]), float(coords[0])
            
        return None
