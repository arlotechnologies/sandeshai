/**
 * Onboarding API Client  Sandesh AI
 * Typed functions for the multi-step onboarding wizard.
 */

import { apiRequest } from './client';
import type { Organization } from './organizations';
import type { Workspace } from './workspaces';

// -- Types ------------------------------------------------------

export interface OnboardingPayload {
  full_name: string;
  role: string;
  company_name: string;
  website?: string;
  industry?: string;
  company_size?: string;
  offering_name?: string;
  offering_description?: string;
  value_prop?: string;
  target_industries?: string;
  target_locations?: string;
  target_roles?: string;
  primary_goal?: string;
  workspace_name?: string;
}

export interface OnboardingResponse {
  organization: Organization;
  workspace: Workspace;
  profile_saved: boolean;
}

// -- API Functions ----------------------------------------------

export async function submitOnboarding(payload: OnboardingPayload): Promise<OnboardingResponse> {
  return apiRequest<OnboardingResponse>('/onboarding/submit', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getOnboardingStatus(): Promise<{ completed: boolean }> {
  return apiRequest<{ completed: boolean }>('/onboarding/status');
}
