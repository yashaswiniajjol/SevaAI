import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { UI_TRANSLATIONS } from './translations.js';

test('one-time administrator signup labels are translated in supported static languages', () => {
  for (const language of ['en', 'kn', 'hi', 'ta']) {
    const translation = UI_TRANSLATIONS[language];
    for (const key of [
      'adminSignUpTitle',
      'adminSignUpSub',
      'adminConfirmPassword',
      'adminSignUp',
      'adminSignUpSuccess',
      'adminSignUpMismatch',
      'adminPasswordMinimum',
      'adminCreateAccount',
      'adminBackToSignIn',
      'adminEligibilityRulesLabel',
      'adminEligibilityRulesHelp',
      'adminEligibilityRulesInvalid',
    ]) {
      assert.ok(translation[key], `${key} missing for ${language}`);
    }
  }
});

test('back and administrator sign-out labels are translated in supported static languages', () => {
  for (const language of ['en', 'kn', 'hi', 'ta']) {
    const translation = UI_TRANSLATIONS[language];
    for (const key of [
      'backButton',
      'adminSignOut',
      'adminSignOutSuccess',
      'adminSignOutFailed',
    ]) {
      assert.ok(translation[key], `${key} missing for ${language}`);
    }
  }
});

test('administrator password-change labels are translated in supported static languages', () => {
  for (const language of ['en', 'kn', 'hi', 'ta']) {
    const translation = UI_TRANSLATIONS[language];
    for (const key of [
      'adminChangePassword',
      'adminCancelPasswordChange',
      'adminCurrentPassword',
      'adminNewPassword',
      'adminConfirmNewPassword',
      'adminSavePassword',
      'adminSavingPassword',
      'adminPasswordChanged',
      'adminPasswordChangeFailed',
    ]) {
      assert.ok(translation[key], `${key} missing for ${language}`);
    }
  }
});

test('backend interface translation fingerprint matches the English UI dictionary', () => {
  const source = readFileSync(
    new URL('../../../backend/routers/translations.py', import.meta.url),
    'utf8',
  );
  const configuredHash = source.match(/UI_TEXTS_SHA256 = "([a-f0-9]+)"/)?.[1];
  const sortedTexts = Object.fromEntries(
    Object.keys(UI_TRANSLATIONS.en)
      .sort()
      .map((key) => [key, UI_TRANSLATIONS.en[key]]),
  );
  const actualHash = createHash('sha256')
    .update(JSON.stringify(sortedTexts), 'utf8')
    .digest('hex');

  assert.equal(configuredHash, actualHash);
});

test('required document labels and verification notes exist in all supported languages', () => {
  for (const language of ['en', 'kn', 'hi', 'ta']) {
    const translation = UI_TRANSLATIONS[language];
    assert.ok(translation.documentsPageHeader);
    assert.ok(translation.mandatoryDocsLabel);
    assert.equal(translation.documentsPageHeader, translation.mandatoryDocsLabel);
    assert.ok(translation.documentsListedNote);
    assert.ok(translation.noDocumentsAvailable);
    assert.ok(translation.invalidDocumentEntries);
    assert.ok(translation.schemeSourceStatusUnknown);
    assert.ok(translation.notAvailable);
  }
});

test('nearby-service copy discloses seeded data and localizes the distance accurately', () => {
  const disclosureChecks = {
    en: /seeded service centre records.*confirm.*travelling/i,
    kn: /ಆರಂಭಿಕವಾಗಿ ಸೇರಿಸಿದ.*ಪ್ರಯಾಣಿಸುವ ಮೊದಲು.*ದೃಢಪಡಿಸಿ/,
    hi: /पहले से जोड़े गए.*यात्रा से पहले.*पुष्टि करें/,
    ta: /முன்கூட்டியே சேர்க்கப்பட்ட.*பயணம் செய்வதற்கு முன்.*உறுதிப்படுத்தவும்/,
  };
  const verificationClaims = {
    en: /verified/i,
    kn: /ಪರಿಶೀಲಿಸಿದ/,
    hi: /सत्यापित/,
    ta: /சரிபார்க்கப்பட்ட/,
  };

  for (const language of ['en', 'kn', 'hi', 'ta']) {
    const translation = UI_TRANSLATIONS[language];
    assert.match(translation.nearbyDirectoryNotice, disclosureChecks[language]);
    assert.ok(translation.nearbyLocationAvailable);
    assert.ok(translation.nearbyLocationUnavailable);
    assert.ok(translation.nearbyPinInvalid);
    assert.ok(translation.nearbyInvalidCoordinates);
    assert.doesNotMatch(translation.nearbyLoading, verificationClaims[language]);
    assert.doesNotMatch(translation.nearbySub, verificationClaims[language]);
  }

  assert.match(UI_TRANSLATIONS.en.nearbyGpsSub, /straight-line distance/i);
  assert.match(UI_TRANSLATIONS.kn.nearbyGpsSub, /ನೇರ ರೇಖೆಯ ಅಂತರ/);
  assert.match(UI_TRANSLATIONS.hi.nearbyGpsSub, /सीधी रेखा की दूरी/);
  assert.match(UI_TRANSLATIONS.ta.nearbyGpsSub, /நேர்கோட்டு தூரத்தின்/);
});

test('nearby page makes no unsupported centre-verification claim and handles GPS fallback neutrally', () => {
  const nearbyPage = readFileSync(new URL('../pages/NearbyServices.jsx', import.meta.url), 'utf8');

  assert.doesNotMatch(nearbyPage, /Verified Location|Location Unverified|verified coordinates only|verified civic centres/i);
  assert.doesNotMatch(nearbyPage, /Davanagere/);
  assert.match(nearbyPage, /if \(isDigits && !isFullIndianPin\(normalizedQuery\)\)/);
  assert.match(nearbyPage, /map\.fitWorld\(\)/);
  assert.match(nearbyPage, /const handleGpsFailure = \(message\) => \{\s*clearGpsResults\(\);/);
});
