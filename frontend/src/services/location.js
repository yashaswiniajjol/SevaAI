export function parseCoordinates(latitude, longitude) {
  if (
    (typeof latitude !== 'number' && typeof latitude !== 'string')
    || (typeof longitude !== 'number' && typeof longitude !== 'string')
    || !String(latitude).trim()
    || !String(longitude).trim()
  ) {
    return null;
  }

  const lat = Number(latitude);
  const lng = Number(longitude);
  if (!Number.isFinite(lat) || lat < -90 || lat > 90) return null;
  if (!Number.isFinite(lng) || lng < -180 || lng > 180) return null;

  return { latitude: lat, longitude: lng };
}

export function isFullIndianPin(value) {
  return /^[0-9]{6}$/.test(value);
}

export function clearGpsSearchState({ setUserLocationInfo, setCenters, lastSearchParamsRef }) {
  setUserLocationInfo(null);
  setCenters([]);
  lastSearchParamsRef.current = {};
}
