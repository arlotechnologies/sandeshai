/**
 * Leads API Client  Sandesh AI
 * Typed functions for lead management, notes, tags, activities, and CSV import.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface Tag {
  id: string;
  workspace_id: string;
  name: string;
  color: string | null;
  created_at: string;
}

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
  status: string;
  source: string;
  created_at: string;
  updated_at: string;
}

export interface Lead {
  id: string;
  workspace_id: string;
  company_id: string | null;
  company_name: string | null;
  first_name: string | null;
  last_name: string | null;
  full_name: string | null;
  email: string | null;
  email_status: string;
  phone: string | null;
  job_title: string | null;
  department: string | null;
  seniority: string | null;
  linkedin_url: string | null;
  country: string | null;
  state: string | null;
  city: string | null;
  location: string | null;
  source: string;
  status: string;
  notes_summary: string | null;
  metadata_json: Record<string, unknown> | null;
  last_contacted_at: string | null;
  tags: Tag[];
  company: Company | null;
  created_at: string;
  updated_at: string;
}

export interface LeadCreatePayload {
  workspace_id: string;
  company_id?: string;
  quick_company_name?: string;
  first_name?: string;
  last_name?: string;
  full_name?: string;
  email?: string;
  email_status?: string;
  phone?: string;
  job_title?: string;
  department?: string;
  seniority?: string;
  linkedin_url?: string;
  country?: string;
  state?: string;
  city?: string;
  location?: string;
  source?: string;
  status?: string;
  tag_ids?: string[];
  metadata_json?: Record<string, unknown>;
}

export interface LeadUpdatePayload {
  company_id?: string;
  first_name?: string;
  last_name?: string;
  full_name?: string;
  email?: string;
  email_status?: string;
  phone?: string;
  job_title?: string;
  department?: string;
  seniority?: string;
  linkedin_url?: string;
  country?: string;
  state?: string;
  city?: string;
  location?: string;
  source?: string;
  status?: string;
  notes_summary?: string;
  tag_ids?: string[];
  metadata_json?: Record<string, unknown>;
}

export interface LeadNote {
  id: string;
  workspace_id: string;
  lead_id: string;
  author_user_id: string;
  author_name: string | null;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface LeadActivity {
  id: string;
  workspace_id: string;
  lead_id: string;
  actor_user_id: string | null;
  actor_name: string | null;
  type: string;
  description: string;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface BulkActionPayload {
  workspace_id: string;
  lead_ids: string[];
  action: 'change_status' | 'add_tag' | 'remove_tag' | 'assign_company' | 'archive';
  status?: string;
  tag_id?: string;
  company_id?: string;
}

export interface CSVImportPreviewPayload {
  filename: string;
  csv_content: string;
}

export interface CSVImportPreviewResponse {
  filename: string;
  total_rows: number;
  headers: string[];
  sample_rows: Record<string, string>[];
}

export interface CSVColumnMapping {
  csv_header: string;
  app_field: string;
}

export interface CSVImportExecutePayload {
  workspace_id: string;
  filename: string;
  csv_content: string;
  mappings: CSVColumnMapping[];
  duplicate_strategy?: 'skip' | 'update' | 'create';
}

export interface CSVImportResult {
  import_id: string;
  status: string;
  total_rows: number;
  created_count: number;
  updated_count: number;
  skipped_count: number;
  error_count: number;
  errors: string[];
}

export interface ImportHistory {
  id: string;
  workspace_id: string;
  user_id: string;
  user_name: string | null;
  filename: string;
  status: string;
  total_rows: number;
  created_count: number;
  updated_count: number;
  skipped_count: number;
  error_count: number;
  created_at: string;
  completed_at: string | null;
}

// -- Lead CRUD --------------------------------------------------

export async function getLeads(
  workspaceId: string,
  params?: { page?: number; page_size?: number; search?: string; status?: string }
): Promise<PaginatedResponse<Lead>> {
  const qs = new URLSearchParams({ workspace_id: workspaceId });
  if (params?.page) qs.set('page', String(params.page));
  if (params?.page_size) qs.set('page_size', String(params.page_size));
  if (params?.search) qs.set('search', params.search);
  if (params?.status) qs.set('status', params.status);
  return apiRequest<PaginatedResponse<Lead>>(`/leads?${qs.toString()}`);
}

export async function getLead(id: string, workspaceId?: string): Promise<Lead> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<Lead>(`/leads/${id}${qs}`);
}

export async function createLead(payload: LeadCreatePayload): Promise<Lead> {
  return apiRequest<Lead>('/leads', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateLead(id: string, payload: LeadUpdatePayload, workspaceId?: string): Promise<Lead> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<Lead>(`/leads/${id}${qs}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteLead(id: string, workspaceId?: string): Promise<void> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  await apiRequest<void>(`/leads/${id}${qs}`, { method: 'DELETE' });
}

export async function bulkLeadAction(payload: BulkActionPayload): Promise<{ message: string; updated_count?: number }> {
  return apiRequest<{ message: string; updated_count?: number }>('/leads/bulk', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

// -- Notes ------------------------------------------------------

export async function getLeadNotes(leadId: string, workspaceId?: string): Promise<LeadNote[]> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<LeadNote[]>(`/leads/${leadId}/notes${qs}`);
}

export async function createLeadNote(leadId: string, content: string, workspaceId?: string): Promise<LeadNote> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<LeadNote>(`/leads/${leadId}/notes${qs}`, {
    method: 'POST',
    body: JSON.stringify({ content }),
  });
}

export async function updateLeadNote(
  leadId: string,
  noteId: string,
  content: string,
  workspaceId?: string
): Promise<LeadNote> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<LeadNote>(`/leads/${leadId}/notes/${noteId}${qs}`, {
    method: 'PATCH',
    body: JSON.stringify({ content }),
  });
}

export async function deleteLeadNote(leadId: string, noteId: string, workspaceId?: string): Promise<void> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  await apiRequest<void>(`/leads/${leadId}/notes/${noteId}${qs}`, {
    method: 'DELETE',
  });
}

// -- Tags -------------------------------------------------------

export async function getTags(workspaceId: string): Promise<Tag[]> {
  return apiRequest<Tag[]>(`/tags?workspace_id=${workspaceId}`);
}

export async function createTag(
  workspaceId: string,
  payload: { name: string; color?: string }
): Promise<Tag> {
  return apiRequest<Tag>(`/tags?workspace_id=${workspaceId}`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function deleteTag(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/tags/${id}`, { method: 'DELETE' });
}

// -- Activities -------------------------------------------------

export async function getLeadActivities(leadId: string, workspaceId?: string): Promise<LeadActivity[]> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<LeadActivity[]>(`/leads/${leadId}/activities${qs}`);
}

// -- CSV Import -------------------------------------------------

export async function previewCSVImport(
  payload: CSVImportPreviewPayload
): Promise<CSVImportPreviewResponse> {
  return apiRequest<CSVImportPreviewResponse>('/leads/import/preview', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function executeCSVImport(payload: CSVImportExecutePayload): Promise<CSVImportResult> {
  return apiRequest<CSVImportResult>('/leads/import', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getImportHistory(workspaceId: string): Promise<ImportHistory[]> {
  return apiRequest<ImportHistory[]>(`/leads/import/history?workspace_id=${workspaceId}`);
}

// -- AI Lead Intelligence & Personalization ----------------------

export interface LeadIntelligence {
  id: string;
  workspace_id: string;
  lead_id: string;
  icp_id: string | null;
  base_score: number;
  ai_adjustment: number;
  final_score: number;
  qualified: boolean;
  confidence: number;
  fit_summary: string | null;
  positive_signals: string[];
  negative_signals: string[];
  recommended_angle: string | null;
  missing_information: string[];
  model: string | null;
  prompt_version: string | null;
  created_at: string;
  updated_at: string;
}

export interface PersonalizationResult {
  personalization_points: string[];
  recommended_angle: string;
  possible_openers: string[];
  cta_suggestions: string[];
}

export interface EmailDraftResult {
  subject: string;
  body: string;
  cta: string;
  personalization_used: string[];
  confidence: number;
  warnings: string[];
}

export async function analyzeLead(workspaceId: string, leadId: string, icpId?: string): Promise<LeadIntelligence> {
  const qs = new URLSearchParams({ workspace_id: workspaceId });
  if (icpId) qs.set('icp_id', icpId);
  return apiRequest<LeadIntelligence>(`/leads/${leadId}/analyze?${qs.toString()}`, { method: 'POST' });
}

export async function getLeadIntelligence(workspaceId: string, leadId: string): Promise<LeadIntelligence> {
  return apiRequest<LeadIntelligence>(`/leads/${leadId}/intelligence?workspace_id=${workspaceId}`);
}

export async function personalizeLead(workspaceId: string, leadId: string): Promise<PersonalizationResult> {
  return apiRequest<PersonalizationResult>(`/leads/${leadId}/personalize?workspace_id=${workspaceId}`, { method: 'POST' });
}

export async function generateEmailDraft(
  workspaceId: string,
  leadId: string,
  options?: { tone?: string; objective?: string; desired_cta?: string; length?: string }
): Promise<EmailDraftResult> {
  return apiRequest<EmailDraftResult>(`/leads/${leadId}/generate-email?workspace_id=${workspaceId}`, {
    method: 'POST',
    body: JSON.stringify(options || {}),
  });
}

export async function batchAnalyzeLeads(
  workspaceId: string,
  leadIds: string[],
  icpId?: string
): Promise<{ total: number; processed: number; failed: number; results: Array<{ lead_id: string; status: string; final_score?: number }> }> {
  return apiRequest('/leads/batch-analyze', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId, lead_ids: leadIds, icp_id: icpId || null }),
  });
}

