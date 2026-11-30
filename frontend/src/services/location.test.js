import assert from 'node:assert/strict';
import test from 'node:test';
import { clearGpsSearchState, isFullIndianPin, parseCoordinates } from './location.js';

test('only complete six-digit Indian PIN codes are accepted for exact search', () => {
  assert.equal(isFullIndianPin('560001'), true);
  assert.equal(isFullIndianPin('56001'), false);
  assert.equal(isFullIndianPin('5600012'), false);
  assert.equal(isFullIndianPin('56A001'), false);
});

test('GPS coordinates must be finite and within latitude and longitude ranges', () => {
  assert.deepEqual(parseCoordinates('12.9', '77.6'), { latitude: 12.9, longitude: 77.6 });
  assert.equal(parseCoordinates(90.1, 0), null);
  assert.equal(parseCoordinates(0, -180.1), null);
  assert.equal(parseCoordinates('', 0), null);
});

test('GPS failure clears prior location, distance results, and GPS search parameters', () => {
  let userLocation = { lat: 12.9, lng: 77.6 };
  let centers = [{ id: 1, distance_km: 4.2 }];
  const lastSearchParamsRef = { current: { lat: 12.9, lng: 77.6 } };

  clearGpsSearchState({
    setUserLocationInfo: (value) => { userLocation = value; },
    setCenters: (value) => { centers = value; },
    lastSearchParamsRef,
  });

  assert.equal(userLocation, null);
  assert.deepEqual(centers, []);
  assert.deepEqual(lastSearchParamsRef.current, {});
});
