import React, { useState, useEffect } from 'react';
import {
  ingestSourceUrl,
  fetchIngestedSources,
  fetchAdminSchemes,
  fetchAdminSession,
  fetchAdminSetup,
  loginAdmin,
  changeAdminPassword,
  signupAdmin,
  logoutAdmin,
  updateAdminScheme,
  deactivateAdminScheme,
  restoreAdminScheme,
  approveSchemeSource,
  actionSourceIngestion
} from '../services/api';
import { RefreshCw, ShieldCheck, Globe, Pencil, Trash2, RotateCcw, LogOut } from 'lucide-react';
import { UI_TRANSLATIONS } from '../services/translations';

export default function Admin({ language }) {
  const t = UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en;
  const text = (key) => t[key] || UI_TRANSLATIONS.en[key] || key;
  const [url, setUrl] = useState('');
  const [loadingIngest, setLoadingIngest] = useState(false);
  const [sources, setSources] = useState([]);
  const [managedSchemes, setManagedSchemes] = useState([]);
  const [adminAuthenticated, setAdminAuthenticated] = useState(false);
  const [checkingAdminSession, setCheckingAdminSession] = useState(true);
  const [adminSignupEnabled, setAdminSignupEnabled] = useState(false);
  const [adminAuthMode, setAdminAuthMode] = useState('login');
  const [adminUsername, setAdminUsername] = useState('');
  const [adminPassword, setAdminPassword] = useState('');
  const [adminConfirmPassword, setAdminConfirmPassword] = useState('');
  const [adminLoginLoading, setAdminLoginLoading] = useState(false);
  const [showPasswordChange, setShowPasswordChange] = useState(false);
  const [currentAdminPassword, setCurrentAdminPassword] = useState('');
  const [newAdminPassword, setNewAdminPassword] = useState('');
  const [confirmNewAdminPassword, setConfirmNewAdminPassword] = useState('');
  const [passwordChangeLoading, setPasswordChangeLoading] = useState(false);
  const [previewIngestion, setPreviewIngestion] = useState(null);
  const [editingScheme, setEditingScheme] = useState(null);
  const [savingScheme, setSavingScheme] = useState(false);
  const [schemeEditForm, setSchemeEditForm] = useState({
    name: '',
    department: '',
    category: '',
    description: '',
    eligibility: '',
    benefits: '',
    documents: '',
    application_steps: ''
  });
  const [editForm, setEditForm] = useState({
    name: '',
    department: '',
    category: 'Agriculture',
    description: '',
    eligibility: '',
    eligibility_rules: '{}',
    benefits: '',
    documents: 'Aadhaar Card, Bank Passbook, Land Record',
    application_steps: ''
  });
  const [message, setMessage] = useState('');

  const loadSources = async () => {
    try {
      const data = await fetchIngestedSources();
      setSources(data);
    } catch (e) {
      console.error(e);
    }
  };

  const loadManagedSchemes = async () => {
    try {
      const data = await fetchAdminSchemes();
      setManagedSchemes(data);
    } catch (e) {
      console.error(e);
      setMessage(e.response?.data?.detail || text('adminCouldNotLoadSchemes'));
    }
  };

  useEffect(() => {
    Promise.all([
      fetchAdminSession()
        .then(() => setAdminAuthenticated(true))
        .catch(() => setAdminAuthenticated(false)),
      fetchAdminSetup()
        .then((setup) => setAdminSignupEnabled(setup.signup_enabled))
        .catch((err) => {
          console.error(err);
          setMessage(
            err.response?.data?.detail
              || (UI_TRANSLATIONS[language] || UI_TRANSLATIONS.en).adminSetupCheckFailed
              || UI_TRANSLATIONS.en.adminSetupCheckFailed
          );
        })
    ]).finally(() => setCheckingAdminSession(false));
  }, [language]);

  useEffect(() => {
    if (adminAuthenticated) {
      loadSources();
      loadManagedSchemes();
    }
  }, [adminAuthenticated]);

  const handleAdminLogin = async (e) => {
    e.preventDefault();
    setAdminLoginLoading(true);
    setMessage('');
    try {
      await loginAdmin({ username: adminUsername.trim(), password: adminPassword });
      setAdminAuthenticated(true);
      setAdminPassword('');
      setAdminUsername('');
    } catch (err) {
      console.error(err);
      setMessage(err.response?.data?.detail || text('adminSignInFailed'));
    } finally {
      setAdminLoginLoading(false);
    }
  };

  const handleAdminSignup = async (e) => {
    e.preventDefault();
    setMessage('');
    if (adminPassword.length < 12) {
      setMessage(text('adminPasswordMinimum'));
      return;
    }
    if (adminPassword !== adminConfirmPassword) {
      setMessage(text('adminSignUpMismatch'));
      return;
    }

    setAdminLoginLoading(true);
    try {
      await signupAdmin({
        username: adminUsername.trim(),
        password: adminPassword,
        confirm_password: adminConfirmPassword
      });
      setAdminUsername(adminUsername.trim());
      setAdminSignupEnabled(false);
      setAdminAuthMode('login');
      setAdminPassword('');
      setAdminConfirmPassword('');
      setMessage(text('adminSignUpSuccess'));
    } catch (err) {
      console.error(err);
      const detail = err.response?.data?.detail;
      if (err.response?.status === 409) {
        setMessage(text('adminSignUpUnavailable'));
      } else if (detail === 'Passwords do not match.') {
        setMessage(text('adminSignUpMismatch'));
      } else {
        setMessage(detail || text('adminSignUpFailed'));
      }
    } finally {
      setAdminLoginLoading(false);
    }
  };

  const handleAdminLogout = async () => {
    try {
      await logoutAdmin();
      setAdminAuthenticated(false);
      setSources([]);
      setManagedSchemes([]);
      setPreviewIngestion(null);
      setEditingScheme(null);
      setUrl('');
      setMessage(text('adminSignOutSuccess'));
    } catch (err) {
      console.error(err);
      setMessage(err.response?.data?.detail || text('adminSignOutFailed'));
    }
  };

  const handleAdminPasswordChange = async (e) => {
    e.preventDefault();
    setMessage('');
    if (newAdminPassword.length < 12) {
      setMessage(text('adminPasswordMinimum'));
      return;
    }
    if (newAdminPassword !== confirmNewAdminPassword) {
      setMessage(text('adminSignUpMismatch'));
      return;
    }

    setPasswordChangeLoading(true);
    try {
      await changeAdminPassword({
        current_password: currentAdminPassword,
        new_password: newAdminPassword
      });
      setCurrentAdminPassword('');
      setNewAdminPassword('');
      setConfirmNewAdminPassword('');
      setShowPasswordChange(false);
      setMessage(text('adminPasswordChanged'));
    } catch (err) {
      console.error(err);
      setMessage(err.response?.data?.detail || text('adminPasswordChangeFailed'));
    } finally {
      setPasswordChangeLoading(false);
    }
  };

  const handleIngestSubmit = async (e) => {
    e.preventDefault();
    if (!url.trim()) return;
    setLoadingIngest(true);
    setMessage('');
    try {
      const res = await ingestSourceUrl(url.trim());
      setMessage(`Successfully fetched & extracted source from ${res.domain}!`);
      setPreviewIngestion(res.extracted_data);

      const fields = res.extracted_data.scheme_fields || {};
      setEditForm({
        name: fields.name || res.extracted_data.title || '',
        department: fields.department || 'Government Department',
        category: fields.category || 'Agriculture',
        description: fields.description || '',
        eligibility: fields.eligibility || '',
        eligibility_rules: (
          fields.eligibility_rules
          && typeof fields.eligibility_rules === 'object'
          && !Array.isArray(fields.eligibility_rules)
        )
          ? JSON.stringify(fields.eligibility_rules, null, 2)
          : '{}',
        benefits: fields.benefits || '',
        documents: Array.isArray(fields.documents) ? fields.documents.join(', ') : 'Aadhaar Card, Bank Passbook',
        application_steps: fields.application_steps || ''
      });
      loadSources();
    } catch (err) {
      console.error(err);
      setMessage(err.response?.data?.detail || 'Extraction failed. Make sure URL is from an allowed domain (.gov.in).');
    } finally {
      setLoadingIngest(false);
    }
  };

  const handleApprove = async (ingestionId) => {
    let eligibilityRules;
    try {
      eligibilityRules = JSON.parse(editForm.eligibility_rules || '{}');
      if (!eligibilityRules || typeof eligibilityRules !== 'object' || Array.isArray(eligibilityRules)) {
        throw new Error('Eligibility rules must be a JSON object.');
      }
    } catch {
      setMessage(text('adminEligibilityRulesInvalid'));
      return;
    }

    try {
      const docsArray = editForm.documents.split(',').map((d) => d.trim()).filter(Boolean);
      const res = await approveSchemeSource({
        ingestion_id: ingestionId,
        name: editForm.name,
        department: editForm.department,
        category: editForm.category,
        description: editForm.description,
        eligibility: editForm.eligibility,
        eligibility_rules: eligibilityRules,
        benefits: editForm.benefits,
        documents: docsArray,
        application_steps: editForm.application_steps
      });
      setMessage(res.message);
      setPreviewIngestion(null);
      loadSources();
    } catch (err) {
      console.error(err);
      setMessage(t.adminApproveFailed || 'Failed to approve scheme.');
    }
  };

  const handleAction = async (ingestionId, actionType) => {
    try {
      const res = await actionSourceIngestion({
        ingestion_id: ingestionId,
        action: actionType
      });
      setMessage(res.message);
      loadSources();
    } catch (e) {
      console.error(e);
    }
  };

  const handleEditScheme = (scheme) => {
    setSchemeEditForm({
      name: scheme.name || '',
      department: scheme.department || '',
      category: scheme.category || '',
      description: scheme.description || '',
      eligibility: scheme.eligibility || '',
      benefits: scheme.benefits || '',
      documents: Array.isArray(scheme.documents)
        ? scheme.documents.filter((document) => typeof document === 'string').join(', ')
        : '',
      application_steps: scheme.application_steps || ''
    });
    setEditingScheme(scheme);
    setMessage('');
  };

  const handleSaveScheme = async (e) => {
    e.preventDefault();
    if (!editingScheme) return;
    setSavingScheme(true);
    setMessage('');
    try {
      const payload = {
        ...schemeEditForm,
        documents: schemeEditForm.documents.split(',').map((document) => document.trim()).filter(Boolean)
      };
      const res = await updateAdminScheme(editingScheme.id, payload);
      setMessage(res.message);
      setEditingScheme(null);
      await loadManagedSchemes();
    } catch (err) {
      console.error(err);
      setMessage(err.response?.data?.detail || text('adminUpdateFailed'));
    } finally {
      setSavingScheme(false);
    }
  };

  const handleDeactivateScheme = async (scheme) => {
    const confirmed = window.confirm(`${text('adminDeactivateConfirm')} (${scheme.name})`);
    if (!confirmed) return;

    try {
      const res = await deactivateAdminScheme(scheme.id);
      setMessage(res.message);
      await loadManagedSchemes();
    } catch (err) {
      console.error(err);
      setMessage(err.response?.data?.detail || text('adminDeactivateFailed'));
    }
  };

  const handleRestoreScheme = async (scheme) => {
    try {
      const res = await restoreAdminScheme(scheme.id);
      setMessage(res.message);
      await loadManagedSchemes();
    } catch (err) {
      console.error(err);
      setMessage(err.response?.data?.detail || text('adminRestoreFailed'));
    }
  };

  return (
    <div className="page-container page-padded">
      <div className="page-header">
        <h2>{t.adminHeader}</h2>
        <p>{t.adminSub}</p>
      </div>

      {message && (
        <div className="admin-status-toast">
          {message}
        </div>
      )}

      {checkingAdminSession ? (
        <div className="loading-container">{t.adminFetching}</div>
      ) : !adminAuthenticated ? (
        <div className="ingest-form-card admin-login-card">
          <h3>
            {adminAuthMode === 'signup'
              ? text('adminSignUpTitle')
              : text('adminSignInTitle')}
          </h3>
          <p>
            {adminAuthMode === 'signup'
              ? text('adminSignUpSub')
              : text('adminSignInSub')}
          </p>
          <form
            onSubmit={adminAuthMode === 'signup' ? handleAdminSignup : handleAdminLogin}
            className="ingest-form"
          >
            <div className="form-group">
              <label htmlFor="admin-username">{text('adminUsername')}</label>
              <input
                id="admin-username"
                type="text"
                value={adminUsername}
                onChange={(e) => setAdminUsername(e.target.value)}
                autoComplete="username"
                maxLength={128}
                required
                className="input-field"
              />
            </div>
            <div className="form-group">
              <label htmlFor="admin-password">{text('adminPassword')}</label>
              <input
                id="admin-password"
                type="password"
                value={adminPassword}
                onChange={(e) => setAdminPassword(e.target.value)}
                autoComplete={adminAuthMode === 'signup' ? 'new-password' : 'current-password'}
                minLength={adminAuthMode === 'signup' ? 12 : undefined}
                required
                className="input-field"
              />
            </div>
            {adminAuthMode === 'signup' && (
              <div className="form-group">
                <label htmlFor="admin-confirm-password">
                  {text('adminConfirmPassword')}
                </label>
                <input
                  id="admin-confirm-password"
                  type="password"
                  value={adminConfirmPassword}
                  onChange={(e) => setAdminConfirmPassword(e.target.value)}
                  autoComplete="new-password"
                  minLength={12}
                  required
                  className="input-field"
                />
                <small>{text('adminPasswordMinimum')}</small>
              </div>
            )}
            <button type="submit" disabled={adminLoginLoading} className="btn-primary">
              {adminLoginLoading
                ? text(adminAuthMode === 'signup' ? 'adminSigningUp' : 'adminSigningIn')
                : text(adminAuthMode === 'signup' ? 'adminSignUp' : 'adminSignIn')}
            </button>
          </form>
          {adminSignupEnabled && (
            <button
              type="button"
              className="btn-secondary admin-auth-toggle"
              onClick={() => {
                setAdminAuthMode(adminAuthMode === 'signup' ? 'login' : 'signup');
                setAdminPassword('');
                setAdminConfirmPassword('');
                setMessage('');
              }}
            >
              {text(adminAuthMode === 'signup' ? 'adminBackToSignIn' : 'adminCreateAccount')}
            </button>
          )}
        </div>
      ) : (
      <>
      <div className="admin-session-bar">
        <span>{text('adminSessionActive')}</span>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => {
            setShowPasswordChange((visible) => !visible);
            setCurrentAdminPassword('');
            setNewAdminPassword('');
            setConfirmNewAdminPassword('');
            setMessage('');
          }}
        >
          {text(showPasswordChange ? 'adminCancelPasswordChange' : 'adminChangePassword')}
        </button>
        <button type="button" className="btn-secondary admin-sign-out-button" onClick={handleAdminLogout}>
          <LogOut size={16} aria-hidden="true" />
          {text('adminSignOut')}
        </button>
      </div>
      {showPasswordChange && (
        <div className="ingest-form-card admin-login-card">
          <h3>{text('adminChangePassword')}</h3>
          <form onSubmit={handleAdminPasswordChange} className="ingest-form">
            <div className="form-group">
              <label htmlFor="admin-current-password">{text('adminCurrentPassword')}</label>
              <input
                id="admin-current-password"
                type="password"
                value={currentAdminPassword}
                onChange={(e) => setCurrentAdminPassword(e.target.value)}
                autoComplete="current-password"
                maxLength={256}
                required
                className="input-field"
              />
            </div>
            <div className="form-group">
              <label htmlFor="admin-new-password">{text('adminNewPassword')}</label>
              <input
                id="admin-new-password"
                type="password"
                value={newAdminPassword}
                onChange={(e) => setNewAdminPassword(e.target.value)}
                autoComplete="new-password"
                minLength={12}
                maxLength={256}
                required
                className="input-field"
              />
            </div>
            <div className="form-group">
              <label htmlFor="admin-confirm-new-password">{text('adminConfirmNewPassword')}</label>
              <input
                id="admin-confirm-new-password"
                type="password"
                value={confirmNewAdminPassword}
                onChange={(e) => setConfirmNewAdminPassword(e.target.value)}
                autoComplete="new-password"
                minLength={12}
                maxLength={256}
                required
                className="input-field"
              />
              <small>{text('adminPasswordMinimum')}</small>
            </div>
            <button type="submit" disabled={passwordChangeLoading} className="btn-primary">
              {text(passwordChangeLoading ? 'adminSavingPassword' : 'adminSavePassword')}
            </button>
          </form>
        </div>
      )}
      <div className="admin-grid-layout">
        <div className="ingest-form-card">
          <h3>{t.adminHeader}</h3>
          <p className="domain-restriction-notice">
            {t.adminDomainNotice}
          </p>

          <form onSubmit={handleIngestSubmit} className="ingest-form">
            <div className="form-group">
              <label>{t.adminOfficialUrlLabel}</label>
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder={t.enterSourceUrl}
                required
                className="input-field"
              />
            </div>

            <button type="submit" disabled={loadingIngest} className="btn-primary">
              {loadingIngest ? t.adminFetching : t.fetchSource}
            </button>
          </form>
        </div>

        <div className="ingested-list-card">
          <h3>{t.adminHistory}</h3>
          <div className="sources-list-table">
            {sources.map((src) => (
              <div key={src.id} className="source-item-row">
                <div className="src-info">
                  <div className="src-domain">
                    <Globe size={14} /> {src.domain}
                  </div>
                  <div className="src-title">{src.extracted_title || src.url}</div>
                  <div className="src-time">{t.adminLastFetched} {new Date(src.last_fetched_at).toLocaleString()}</div>
                </div>

                <div className="src-status-col">
                  <span className={`status-pill ${src.status}`}>
                    {src.status.toUpperCase()}
                  </span>
                </div>

                <div className="src-actions-col">
                  <button
                    onClick={() => handleAction(src.id, 'refresh')}
                    className="icon-action-btn"
                    title="Refresh content hash"
                  >
                    <RefreshCw size={16} />
                  </button>
                  {src.status === 'extracted' && (
                    <button
                      onClick={() => setPreviewIngestion(src.extracted_data)}
                      className="btn-primary-sm"
                    >
                      {t.adminReview}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="ingested-list-card admin-schemes-list">
        <h3>{text('adminManageSchemes')}</h3>
        <p>{text('adminInactiveSchemesNote')}</p>
        <div className="sources-list-table">
          {managedSchemes.map((scheme) => (
            <div key={scheme.id} className="source-item-row">
              <div className="src-info">
                <div className="src-title">{scheme.name}</div>
                <div className="src-time">
                  ID: {scheme.id} · {scheme.category} · {scheme.verification_status} · {scheme.active_status ? text('adminSchemeActive') : text('adminSchemeInactive')}
                </div>
              </div>
              <div className="src-actions-col">
                <button
                  type="button"
                  onClick={() => handleEditScheme(scheme)}
                  className="btn-secondary"
                >
                  <Pencil size={15} /> {text('adminEditScheme')}
                </button>
                {scheme.active_status ? (
                  <button
                    type="button"
                    onClick={() => handleDeactivateScheme(scheme)}
                    className="btn-secondary"
                  >
                    <Trash2 size={15} /> Deactivate
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => handleRestoreScheme(scheme)}
                    className="btn-secondary"
                  >
                    <RotateCcw size={15} /> Restore
                  </button>
                )}
              </div>
            </div>
          ))}
          {managedSchemes.length === 0 && <p>No schemes available to manage.</p>}
        </div>
      </div>

      {editingScheme && (
        <div className="review-modal-overlay">
          <div className="review-modal-card">
            <div className="modal-header">
              <h3>{text('adminEditScheme')}</h3>
              <span className="source-url-badge">{editingScheme.name}</span>
            </div>

            <form onSubmit={handleSaveScheme}>
              <div className="modal-body-form">
                <p className="domain-restriction-notice">
                  {text('adminEligibilityEditNote')}
                </p>
                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="managed-scheme-name">{text('adminSchemeName')}</label>
                    <input
                      id="managed-scheme-name"
                      type="text"
                      value={schemeEditForm.name}
                      onChange={(e) => setSchemeEditForm({ ...schemeEditForm, name: e.target.value })}
                      className="input-field"
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label htmlFor="managed-scheme-department">{text('adminDepartment')}</label>
                    <input
                      id="managed-scheme-department"
                      type="text"
                      value={schemeEditForm.department}
                      onChange={(e) => setSchemeEditForm({ ...schemeEditForm, department: e.target.value })}
                      className="input-field"
                      required
                    />
                  </div>
                </div>

                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="managed-scheme-category">{text('adminCategory')}</label>
                    <input
                      id="managed-scheme-category"
                      type="text"
                      value={schemeEditForm.category}
                      onChange={(e) => setSchemeEditForm({ ...schemeEditForm, category: e.target.value })}
                      className="input-field"
                      required
                    />
                  </div>
                  <div className="form-group">
                    <label htmlFor="managed-scheme-documents">{text('adminListedDocuments')}</label>
                    <input
                      id="managed-scheme-documents"
                      type="text"
                      value={schemeEditForm.documents}
                      onChange={(e) => setSchemeEditForm({ ...schemeEditForm, documents: e.target.value })}
                      className="input-field"
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label htmlFor="managed-scheme-description">{text('adminDescription')}</label>
                  <textarea
                    id="managed-scheme-description"
                    rows={2}
                    value={schemeEditForm.description}
                    onChange={(e) => setSchemeEditForm({ ...schemeEditForm, description: e.target.value })}
                    className="textarea-field"
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="managed-scheme-eligibility">{text('adminEligibilitySummary')}</label>
                  <textarea
                    id="managed-scheme-eligibility"
                    rows={2}
                    value={schemeEditForm.eligibility}
                    onChange={(e) => setSchemeEditForm({ ...schemeEditForm, eligibility: e.target.value })}
                    className="textarea-field"
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="managed-scheme-benefits">{text('adminBenefits')}</label>
                  <textarea
                    id="managed-scheme-benefits"
                    rows={2}
                    value={schemeEditForm.benefits}
                    onChange={(e) => setSchemeEditForm({ ...schemeEditForm, benefits: e.target.value })}
                    className="textarea-field"
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="managed-scheme-steps">{text('adminApplicationSteps')}</label>
                  <textarea
                    id="managed-scheme-steps"
                    rows={3}
                    value={schemeEditForm.application_steps}
                    onChange={(e) => setSchemeEditForm({ ...schemeEditForm, application_steps: e.target.value })}
                    className="textarea-field"
                    required
                  />
                </div>
              </div>

              <div className="modal-footer">
                <button
                  type="button"
                  onClick={() => setEditingScheme(null)}
                  className="btn-secondary"
                  disabled={savingScheme}
                >
                  {text('adminCancel')}
                </button>
                <button type="submit" className="btn-primary" disabled={savingScheme}>
                  {savingScheme ? text('adminSaving') : text('adminSaveChanges')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {previewIngestion && (
        <div className="review-modal-overlay">
          <div className="review-modal-card">
            <div className="modal-header">
              <h3>Review & Verify Extracted Scheme Data</h3>
              <span className="source-url-badge">{previewIngestion.url}</span>
            </div>

            <div className="modal-body-form">
              <div className="form-row">
                <div className="form-group">
                  <label>Scheme Name:</label>
                  <input
                    type="text"
                    value={editForm.name}
                    onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                    className="input-field"
                  />
                </div>
                <div className="form-group">
                  <label>Department:</label>
                  <input
                    type="text"
                    value={editForm.department}
                    onChange={(e) => setEditForm({ ...editForm, department: e.target.value })}
                    className="input-field"
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Category:</label>
                  <select
                    value={editForm.category}
                    onChange={(e) => setEditForm({ ...editForm, category: e.target.value })}
                    className="select-field"
                  >
                    <option value="Agriculture">Agriculture</option>
                    <option value="Education">Education</option>
                    <option value="Women Welfare">Women Welfare</option>
                    <option value="Health">Health</option>
                  </select>
                </div>
                <div className="form-group">
                  <label>Required Documents (comma separated):</label>
                  <input
                    type="text"
                    value={editForm.documents}
                    onChange={(e) => setEditForm({ ...editForm, documents: e.target.value })}
                    className="input-field"
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Description:</label>
                <textarea
                  rows={2}
                  value={editForm.description}
                  onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
                  className="textarea-field"
                />
              </div>

              <div className="form-group">
                <label>Eligibility Criteria Summary:</label>
                <textarea
                  rows={2}
                  value={editForm.eligibility}
                  onChange={(e) => setEditForm({ ...editForm, eligibility: e.target.value })}
                  className="textarea-field"
                />
              </div>

              <div className="form-group">
                <label>{t.adminEligibilityRulesLabel}</label>
                <textarea
                  rows={5}
                  value={editForm.eligibility_rules}
                  onChange={(e) => setEditForm({ ...editForm, eligibility_rules: e.target.value })}
                  className="textarea-field"
                  spellCheck="false"
                />
                <small>{t.adminEligibilityRulesHelp}</small>
              </div>

              <div className="form-group">
                <label>Benefits & Financial Assistance:</label>
                <textarea
                  rows={2}
                  value={editForm.benefits}
                  onChange={(e) => setEditForm({ ...editForm, benefits: e.target.value })}
                  className="textarea-field"
                />
              </div>

              <div className="form-group">
                <label>Application Steps:</label>
                <textarea
                  rows={3}
                  value={editForm.application_steps}
                  onChange={(e) => setEditForm({ ...editForm, application_steps: e.target.value })}
                  className="textarea-field"
                />
              </div>
            </div>

            <div className="modal-footer">
              <button
                onClick={() => setPreviewIngestion(null)}
                className="btn-secondary"
              >
                Cancel
              </button>
              <button
                onClick={() => handleApprove(sources.find((s) => s.url === previewIngestion.url)?.id)}
                className="btn-primary"
              >
                <ShieldCheck size={18} />
                <span>{t.approvePublish}</span>
              </button>
            </div>
          </div>
        </div>
      )}
      </>
      )}
    </div>
  );
}
