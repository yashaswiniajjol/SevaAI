import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL
  || (import.meta.env.DEV ? 'http://localhost:8001/api' : '/api');

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const processChat = async (payload) => {
  const res = await api.post('/chat', payload, { timeout: 45000 });
  return res.data;
};

export const resetChatSession = async (sessionId) => {
  const res = await api.post('/chat/reset', { session_id: sessionId });
  return res.data;
};

export const fetchSchemes = async (params = {}) => {
  // params: { category, search, status, language }
  const res = await api.get('/schemes', { params });
  return res.data;
};

export const fetchSchemeDetail = async (id, language = 'en') => {
  const res = await api.get(`/schemes/${id}`, { params: { language } });
  return res.data;
};

export const checkEligibility = async (payload) => {
  const res = await api.post('/eligibility/check', payload);
  return res.data;
};

export const fetchNearbyServices = async (params = {}) => {
  const res = await api.get('/services/nearby', { params });
  return res.data;
};

export const fetchInterfaceTranslations = async (language, texts) => {
  const res = await api.post('/translations/interface', { language, texts });
  return res.data;
};

export const ingestSourceUrl = async (url) => {
  const res = await api.post('/admin/sources/ingest', { url });
  return res.data;
};

export const fetchIngestedSources = async () => {
  const res = await api.get('/admin/sources');
  return res.data;
};

export const fetchAdminSchemes = async () => {
  const res = await api.get('/admin/schemes');
  return res.data;
};

export const loginAdmin = async (payload) => {
  const res = await api.post('/admin/auth/login', payload);
  return res.data;
};

export const changeAdminPassword = async (payload) => {
  const res = await api.post('/admin/auth/change-password', payload);
  return res.data;
};

export const fetchAdminSetup = async () => {
  const res = await api.get('/admin/auth/setup');
  return res.data;
};

export const signupAdmin = async (payload) => {
  const res = await api.post('/admin/auth/signup', payload);
  return res.data;
};

export const fetchAdminSession = async () => {
  const res = await api.get('/admin/auth/session');
  return res.data;
};

export const logoutAdmin = async () => {
  const res = await api.post('/admin/auth/logout');
  return res.data;
};

export const updateAdminScheme = async (id, payload) => {
  const res = await api.put(`/admin/schemes/${id}`, payload);
  return res.data;
};

export const deactivateAdminScheme = async (id) => {
  const res = await api.delete(`/admin/schemes/${id}`);
  return res.data;
};

export const restoreAdminScheme = async (id) => {
  const res = await api.post(`/admin/schemes/${id}/restore`);
  return res.data;
};

export const approveSchemeSource = async (payload) => {
  const res = await api.post('/admin/sources/approve', payload);
  return res.data;
};

export const actionSourceIngestion = async (payload) => {
  const res = await api.post('/admin/sources/action', payload);
  return res.data;
};

export const requestTTSAudio = async (text, language) => {
  const res = await api.post('/speech/tts', { text, language });
  return res.data;
};

export default api;
