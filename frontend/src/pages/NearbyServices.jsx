import React, { useState, useEffect, useRef } from 'react';
import { fetchNearbyServices } from '../services/api';
import { MapPin, Phone, Building2, Compass, Navigation, AlertCircle, Map as MapIcon } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';
import { clearGpsSearchState, isFullIndianPin, parseCoordinates } from '../services/location';

export default function NearbyServices({ language }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const [query, setQuery] = useState('');
  const [centers, setCenters] = useState([]);
  const [loading, setLoading] = useState(true);
  const [userLocationInfo, setUserLocationInfo] = useState(null);
  const [geoError, setGeoError] = useState('');
  const [fetchError, setFetchError] = useState('');
  const [pinSearchError, setPinSearchError] = useState('');
  const [mapLoadFailed, setMapLoadFailed] = useState(false);
  const [translationWarnings, setTranslationWarnings] = useState([]);
  const mapRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markerLayerRef = useRef(null);
  const markersRef = useRef({});
  const renderedMapDataRef = useRef({ centers: null, userLocationInfo: null });
  const [mapReadyVersion, setMapReadyVersion] = useState(0);
  const lastSearchParamsRef = useRef({});

  const loadCenters = async (params = {}) => {
    lastSearchParamsRef.current = params;
    setLoading(true);
    setFetchError('');
    try {
      const res = await fetchNearbyServices({ ...params, language });
      setCenters(res.centers || []);
      setTranslationWarnings(Array.isArray(res.translation_warnings) ? res.translation_warnings : []);
    } catch (e) {
      console.error(e);
      if (params.lat !== undefined || params.lng !== undefined) {
        clearGpsSearchState({ setUserLocationInfo, setCenters, lastSearchParamsRef });
      }
      setFetchError(
        e.response?.status === 422
          ? t.nearbyInvalidCoordinates
          : t.loadError || 'Could not load service centres. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCenters(lastSearchParamsRef.current);
  }, [language]);

  // Keep the Leaflet instance alive while search results and GPS state change.
  useEffect(() => {
    const container = mapRef.current;
    if (!container) return undefined;

    let cancelled = false;
    let resizeObserver = null;
    let invalidateTimer = null;
    let script = null;
    let onScriptLoad = null;
    let onScriptError = null;

    const initLeaflet = () => {
      if (cancelled || !window.L || mapInstanceRef.current) return;

      const L = window.L;
      const map = L.map(mapRef.current, {
        zoomControl: true,
        scrollWheelZoom: true,
        touchZoom: true
      });
      map.fitWorld();
      mapInstanceRef.current = map;

      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors',
        maxZoom: 18
      }).addTo(map);
      markerLayerRef.current = L.layerGroup().addTo(map);
      setMapLoadFailed(false);
      setMapReadyVersion((version) => version + 1);

      // Invalidate map size after DOM settles so tiles never render grey
      invalidateTimer = setTimeout(() => {
        if (!cancelled && mapInstanceRef.current === map) {
          map.invalidateSize();
        }
      }, 150);

      // Setup dynamic ResizeObserver
      if (window.ResizeObserver) {
        resizeObserver = new ResizeObserver(() => {
          if (!cancelled && mapInstanceRef.current === map) {
            map.invalidateSize();
          }
        });
        resizeObserver.observe(container);
      }
    };

    if (window.L) {
      initLeaflet();
    } else {
      script = document.querySelector('script[data-sevaai-leaflet]')
        || document.querySelector('script[src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"]');
      if (!script) {
        script = document.createElement('script');
        script.src = 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';
        script.dataset.sevaaiLeaflet = 'true';
        document.body.appendChild(script);
      }
      onScriptLoad = initLeaflet;
      onScriptError = () => {
        if (!cancelled) setMapLoadFailed(true);
      };
      script.addEventListener('load', onScriptLoad);
      script.addEventListener('error', onScriptError);
    }

    return () => {
      cancelled = true;
      if (invalidateTimer) clearTimeout(invalidateTimer);
      if (resizeObserver) {
        resizeObserver.disconnect();
      }
      if (script && onScriptLoad) {
        script.removeEventListener('load', onScriptLoad);
      }
      if (script && onScriptError) {
        script.removeEventListener('error', onScriptError);
      }
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
      markerLayerRef.current = null;
      markersRef.current = {};
    };
  }, []);

  useEffect(() => {
    const map = mapInstanceRef.current;
    const markerLayer = markerLayerRef.current;
    if (!map || !markerLayer || !window.L) return;

    const dataChanged = (
      renderedMapDataRef.current.centers !== centers
      || renderedMapDataRef.current.userLocationInfo !== userLocationInfo
    );
    const L = window.L;
    markerLayer.clearLayers();
    markersRef.current = {};
    const bounds = [];

    const userCoordinates = userLocationInfo
      ? parseCoordinates(userLocationInfo.lat, userLocationInfo.lng)
      : null;
    if (userCoordinates) {
      const { latitude, longitude } = userCoordinates;
      bounds.push([latitude, longitude]);
      const userIcon = L.divIcon({
        className: 'custom-user-marker',
        html: '<div style="background-color: #3b82f6; width: 18px; height: 18px; border-radius: 50%; border: 3px solid #ffffff; box-shadow: 0 0 12px #3b82f6;"></div>',
        iconSize: [20, 20],
        iconAnchor: [10, 10]
      });
      L.marker([latitude, longitude], { icon: userIcon })
        .addTo(markerLayer)
        .bindPopup(`<b>📍 ${t.nearbyYourLocation}</b><br/>${userLocationInfo.name}`);
    }

    centers.forEach((center) => {
      const coordinates = parseCoordinates(center.latitude, center.longitude);
      if (!coordinates) return;

      const { latitude, longitude } = coordinates;
      bounds.push([latitude, longitude]);
      const centerIcon = L.divIcon({
        className: 'custom-center-marker',
        html: '<div style="background-color: #10b981; width: 16px; height: 16px; border-radius: 50%; border: 2px solid #ffffff; box-shadow: 0 0 10px #10b981;"></div>',
        iconSize: [18, 18],
        iconAnchor: [9, 9]
      });
      const popupContent = `
        <div style="font-family: Inter, sans-serif; padding: 4px; min-width: 180px;">
          <strong style="color: #0f172a; font-size: 14px;">${center.display_name || center.name}</strong><br/>
          <span style="color: #10b981; font-size: 12px; font-weight: 600;">${center.display_type || center.type}</span><br/>
          <small style="color: #475569;">${center.display_address || center.address}</small><br/>
          ${center.distance_km !== null ? `<span style="color: #2563eb; font-weight: 600; font-size: 12px;">📍 ${center.distance_km} km away</span><br/>` : ''}
          ${center.contact_phone ? `<span style="font-size: 12px; color: #334155;">📞 ${center.contact_phone}</span>` : ''}
        </div>
      `;
      const marker = L.marker([latitude, longitude], { icon: centerIcon })
        .addTo(markerLayer)
        .bindPopup(popupContent);
      markersRef.current[center.id] = marker;
    });

    if (dataChanged) {
      if (bounds.length > 1) {
        map.fitBounds(bounds, { padding: [40, 40] });
      } else if (bounds.length === 1) {
        map.setView(bounds[0], 14);
      } else {
        map.fitWorld();
      }
    }
    renderedMapDataRef.current = { centers, userLocationInfo };
    map.invalidateSize();
  }, [centers, userLocationInfo, t.nearbyYourLocation, mapReadyVersion]);

  const handleFocusCenter = (center) => {
    const coordinates = parseCoordinates(center.latitude, center.longitude);
    if (!mapInstanceRef.current || !coordinates) return;
    const cLat = coordinates.latitude;
    const cLng = coordinates.longitude;
    mapInstanceRef.current.flyTo([cLat, cLng], 15, { duration: 1.0 });
    const marker = markersRef.current[center.id];
    if (marker) {
      marker.openPopup();
    }
    if (mapRef.current && window.innerWidth < 768) {
      mapRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    const normalizedQuery = query.trim();
    const isDigits = /^[0-9]+$/.test(normalizedQuery);
    if (isDigits && !isFullIndianPin(normalizedQuery)) {
      setPinSearchError(t.nearbyPinInvalid);
      return;
    }

    setPinSearchError('');
    setUserLocationInfo(null);
    setGeoError('');
    loadCenters(isDigits
      ? { pincode: normalizedQuery }
      : { query: normalizedQuery, city: normalizedQuery });
  };

  const clearGpsResults = () => {
    clearGpsSearchState({ setUserLocationInfo, setCenters, lastSearchParamsRef });
  };

  const handleGpsFailure = (message) => {
    clearGpsResults();
    setGeoError(message);
    loadCenters({});
  };

  const handleUseRealLocation = () => {
    clearGpsResults();
    setGeoError('');
    if (!navigator.geolocation) {
      handleGpsFailure(t.nearbyUnsupported);
      return;
    }

    setLoading(true);

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const { latitude, longitude } = position.coords;
        const coordinates = parseCoordinates(latitude, longitude);
        if (!coordinates) {
          handleGpsFailure(t.nearbyInvalidCoordinates);
          return;
        }

        try {
          const revRes = await fetch(
            `https://nominatim.openstreetmap.org/reverse?lat=${coordinates.latitude}&lon=${coordinates.longitude}&format=json`
          );
          const revData = await revRes.json();
          const address = revData.address || {};
          const detectedCity = address.city || address.town || address.village || address.suburb || 'Current Location';
          const detectedPincode = address.postcode || '';

          setUserLocationInfo({
            lat: coordinates.latitude,
            lng: coordinates.longitude,
            name: `${detectedCity} ${detectedPincode ? `(PIN: ${detectedPincode})` : ''}`
          });
        } catch {
          setUserLocationInfo({
            lat: coordinates.latitude,
            lng: coordinates.longitude,
            name: 'Current Location'
          });
        }

        loadCenters({ lat: coordinates.latitude, lng: coordinates.longitude });
      },
      (err) => {
        console.error('Geolocation error:', err);
        handleGpsFailure(`${t.nearbyLocationError}: ${err.message}. ${t.nearbyAllowLocation}`);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  return (
    <div className="page-container page-padded">
      <div className="page-header">
        <h2>{t.nearbyHeader}</h2>
        <p>{t.nearbySub}</p>
      </div>

      <div className="nearby-directory-notice" role="note">
        {t.nearbyDirectoryNotice}
      </div>

      <div className="nearby-search-bar">
        <form onSubmit={handleSearchSubmit} className="search-box full-flex">
          <MapPin size={18} className="search-icon" />
          <input
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPinSearchError('');
            }}
            placeholder={t.enterCityPincode}
            className="search-input"
            aria-invalid={Boolean(pinSearchError)}
            aria-describedby={pinSearchError ? 'nearby-pin-search-error' : undefined}
          />
          <button type="submit" className="btn-primary">{t.searchCenters}</button>
        </form>

        <button onClick={handleUseRealLocation} className="btn-primary flex-center location-btn">
          <Compass size={18} />
          <span>{t.useLocationBtn}</span>
        </button>
      </div>

      {pinSearchError && (
        <p id="nearby-pin-search-error" className="nearby-pin-error" role="alert">{pinSearchError}</p>
      )}

      {geoError && (
        <div className="geo-error-banner">
          <AlertCircle size={16} />
          <span>{geoError}</span>
        </div>
      )}

      {userLocationInfo && (
        <div className="location-detected-card">
          <Navigation size={18} className="icon-nav" />
          <div>
            <strong>{t.nearbyGpsTitle}</strong> {userLocationInfo.name} ({userLocationInfo.lat.toFixed(4)}° N, {userLocationInfo.lng.toFixed(4)}° E)
            <p className="subtext">{t.nearbyGpsSub}</p>
          </div>
        </div>
      )}

      {/* Interactive OpenStreetMap Map */}
      <div className="map-wrapper-card">
        <div className="map-title-bar">
          <MapIcon size={18} />
          <span>{t.nearbyMapTitle}</span>
        </div>
        {mapLoadFailed && (
          <p className="nearby-map-error" role="alert">{t.nearbyMapError}</p>
        )}
        <div ref={mapRef} className="interactive-leaflet-map"></div>
      </div>

      {loading ? (
        <div className="loading-container">{t.nearbyLoading}</div>
      ) : fetchError ? (
        <div className="error-state-card" style={{ padding: '24px', textAlign: 'center', background: '#fee2e2', borderRadius: '8px', border: '1px solid #f87171', margin: '20px 0' }}>
          <AlertCircle size={32} style={{ color: '#dc2626', marginBottom: '8px' }} />
          <p style={{ color: '#991b1b', fontWeight: 600, marginBottom: '12px' }}>{fetchError}</p>
          <button type="button" onClick={() => loadCenters(lastSearchParamsRef.current)} className="btn-primary" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
            {t.retry || 'Retry'}
          </button>
        </div>
      ) : centers.length === 0 ? (
        <div className="empty-state">{t.nearbyEmpty}</div>
      ) : (
        <>
        {translationWarnings.length > 0 && (
          <div className="translation-warning" role="status" aria-live="polite">
            {[...new Set(translationWarnings)].join(' ')}
          </div>
        )}
        <div className="centers-grid">
          {centers.map((center) => (
            <div key={center.id} className="center-card clickable" onClick={() => handleFocusCenter(center)} title="Click to locate on map">
              <div className="center-header">
                <Building2 size={20} className="center-icon" />
                <div>
                  <div className="center-badge-row">
                    <span className="center-type-badge">{center.display_type || center.type}</span>
                    {parseCoordinates(center.latitude, center.longitude) ? (
                      <span className="badge-location-sm">{t.nearbyLocationAvailable}</span>
                    ) : (
                      <span className="badge-location-sm">{t.nearbyLocationUnavailable}</span>
                    )}
                  </div>
                  <h3 className="center-name">{center.display_name || center.name}</h3>
                </div>
              </div>

              <div className="center-body">
                <p className="center-address">{center.display_address || center.address}</p>
                <div className="center-location-row">
                  <span><strong>{t.nearbyCityDistrict}</strong> {center.display_city || center.city}, {center.display_district || center.district}</span>
                  <span><strong>{t.nearbyPin}</strong> {center.pincode}</span>
                </div>

                {center.distance_km !== null && center.distance_km !== undefined && (
                  <div className="center-distance-badge">
                    <Navigation size={14} /> <strong>{center.distance_km} km</strong> {t.nearbyAway}
                  </div>
                )}

                {center.contact_phone && (
                  <div className="center-phone">
                    <Phone size={14} /> {center.contact_phone}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
        </>
      )}
    </div>
  );
}
