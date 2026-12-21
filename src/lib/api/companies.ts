/**
 * Companies API Client  Sandesh AI
 * Typed functions for target company management.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface Company {
  id: string;
  workspace_id: string;
  name: string;
  domain: string | null;
  website: string | null;
  industry: string | null;
  company_size: string | null;
  employee_count: number | null;
  country: string | null;
  state: string | null;
  city: string | null;
  location: string | null;
  size: string | null;
  description: string | null;
  linkedin_url: string | null;
  phone: string | null;
  logo_url: string | null;
  status: string;
  source: string;
  metadata_json: Record<string, unknown> | null;
  leads_count: number;
  created_at: string;
  updated_at: string;
}

export interface CompanyCreatePayload {
  workspace_id: string;
  name: string;
  domain?: string;
  website?: string;
  industry?: string;
  company_size?: string;
  employee_count?: number;
  country?: string;
  state?: string;
  city?: string;
  location?: string;
  description?: string;
  linkedin_url?: string;
  phone?: string;
  logo_url?: string;
  status?: string;
  source?: string;
  metadata_json?: Record<string, unknown>;
}

export interface CompanyUpdatePayload {
  name?: string;
  domain?: string;
  website?: string;
  industry?: string;
  company_size?: string;
  employee_count?: number;
  country?: string;
  state?: string;
  city?: string;
  location?: string;
  description?: string;
  linkedin_url?: string;
  phone?: string;
  logo_url?: string;
  status?: string;
  source?: string;
  metadata_json?: Record<string, unknown>;
}

export interface PaginatedCompanies {
  items: Company[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

// -- API Functions ----------------------------------------------

export async function getCompanies(
  workspaceId: string,
  params?: { page?: number; page_size?: number; search?: string; industry?: string }
): Promise<PaginatedCompanies> {
  const qs = new URLSearchParams({ workspace_id: workspaceId });
  if (params?.page) qs.set('page', String(params.page));
  if (params?.page_size) qs.set('page_size', String(params.page_size));
  if (params?.search) qs.set('search', params.search);
  if (params?.industry) qs.set('industry', params.industry);
  return apiRequest<PaginatedCompanies>(`/companies?${qs.toString()}`);
}

export async function getCompany(id: string, workspaceId?: string): Promise<Company> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<Company>(`/companies/${id}${qs}`);
}

export async function createCompany(payload: CompanyCreatePayload): Promise<Company> {
  return apiRequest<Company>('/companies', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateCompany(id: string, payload: CompanyUpdatePayload, workspaceId?: string): Promise<Company> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<Company>(`/companies/${id}${qs}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteCompany(id: string, workspaceId?: string): Promise<void> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  await apiRequest<void>(`/companies/${id}${qs}`, { method: 'DELETE' });
}

// -- AI Company Intelligence ------------------------------------

export interface CompanyIntelligence {
  id: string;
  workspace_id: string;
  company_id: string;
  summary: string | null;
  known_signals: string[];
  inferences: string[];
  potential_needs: string[];
  suggested_angles: string[];
  model: string | null;
  prompt_version: string | null;
  created_at: string;
  updated_at: string;
}

export async function analyzeCompany(workspaceId: string, companyId: string): Promise<CompanyIntelligence> {
  return apiRequest<CompanyIntelligence>(`/companies/${companyId}/analyze?workspace_id=${workspaceId}`, { method: 'POST' });
}

export async function getCompanyIntelligence(workspaceId: string, companyId: string): Promise<CompanyIntelligence> {
  return apiRequest<CompanyIntelligence>(`/companies/${companyId}/intelligence?workspace_id=${workspaceId}`);
}

